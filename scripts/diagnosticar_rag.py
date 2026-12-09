"""Diagnóstico local de la Etapa 3. Las trazas se capturan en memoria."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import re
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from normativa.config import Settings, settings
from normativa.corpus.db import get_connection
from normativa.generation.conversation import HistoryMessage, corpus_fingerprint
from normativa.generation.citations import load_evidence
from normativa.generation.generator import NormativeGenerator, complete_request, context_references
from normativa.generation.providers import GenerationError, GenerationRequest
from normativa.generation.token_budget import token_counter
from normativa.generation.rag_service import RAGService, authorized_versions
from normativa.retrieval.context_expander import procedure_subsection
from normativa.retrieval.embedding_context import STRATEGY, contextualize, snapshot
from normativa.retrieval.models import RetrievalResult, RetrievedChunk
from normativa.retrieval.retriever import NormativeRetriever
from normativa.tracing.db import get_trace
from normativa.tracing.models import QueryTrace, elapsed

ROOT = Path(__file__).resolve().parents[1]
BASE_PROMPT = ROOT / "docs/iteracion_02/03_motor_rag/09_prompt_linea_base.txt"
BASE_OPTIONS = {
    "RAG_TOP_K": 6, "RAG_MAX_CONTEXT_CHUNKS": 12, "RAG_CONTEXT_TOKENS": 10240,
    "RAG_OUTPUT_TOKENS": 1400, "RAG_TEMPLATE_RESERVE_TOKENS": 256, "RAG_TOKEN_ESTIMATION": "bytes",
    "RAG_EXPANSION_UNITS": 2, "RAG_MAX_EXPANDED_CHUNKS": None, "RAG_MIN_SCORE": 0.0,
}


_PRIVATE_KEYS = re.compile(
    r"^(?:thinking|reasoning(?:_content|_details)?|chain_of_thought|authorization|password|secret|"
    r"api[_-]?key|access[_-]?token|credentials|tool_calls)$", re.I,
)
_THINK = re.compile(r"<(?:think|thinking|reasoning)(?:\s[^>]*)?>.*?(?:</(?:think|thinking|reasoning)>|\Z)", re.I | re.S)
_SECRET = re.compile(
    r"\b(?:Bearer\s+\S+|(?:api[_ -]?key|password|contraseña|secret|access[_ -]?token)"
    r"\s*[:=]\s*[^\s,;]+)", re.I,
)


def sanitize(value, secrets: set[str]):
    """Excluye campos privados, razonamiento etiquetado y secretos locales conocidos."""
    if isinstance(value, dict):
        return {sanitize(key, secrets): sanitize(item, secrets) for key, item in value.items()
                if not _PRIVATE_KEYS.fullmatch(key)}
    if isinstance(value, list):
        return [sanitize(item, secrets) for item in value]
    if isinstance(value, str):
        try:
            parsed = json.loads(value) if value.lstrip().startswith(("{", "[")) else None
        except ValueError:
            parsed = None
        if isinstance(parsed, (dict, list)):
            safe = sanitize(parsed, secrets)
            if safe != parsed:
                return json.dumps(safe, ensure_ascii=False)
        value = _THINK.sub("[razonamiento omitido]", value)
        for secret in sorted(secrets, key=len, reverse=True):
            value = value.replace(secret, "[secreto omitido]")
        return _SECRET.sub("[secreto omitido]", value)
    return value


def save_report(path: Path, data: dict | list) -> None:
    """Escribe de forma atómica con permisos locales de propietario."""
    content = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
            handle.flush()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def list_chunks(config: Settings, *, document=None, version=None, article=None, paragraph=None,
                literal=None, section=None, activity=None, ids: list[str] | None = None,
                version_ids: list[str] | None = None) -> list[dict]:
    if version_ids is None:
        version_ids = [item.id for item in authorized_versions(config.SQLITE_PATH)]
    if not version_ids or ids == []:
        return []
    conditions = [f"c.version_id IN ({','.join('?' for _ in version_ids)})"]
    values = list(version_ids)
    if ids is not None:
        conditions.append(f"c.id IN ({','.join('?' for _ in ids)})")
        values.extend(ids)
    for column, value in (
        ("version_id", version), ("paragrafo_numero", paragraph), ("inciso_marker", literal),
        ("articulo_numero", activity if activity is not None else article),
    ):
        if value is not None:
            conditions.append(f"c.{column} = ? COLLATE NOCASE")
            values.append(value)
    if activity is not None:
        conditions.append("c.articulo_tipo = 'actividad_procedimiento'")
    elif article is not None:
        conditions.append("c.articulo_tipo IN ('reglamento', 'acuerdo')")
    with get_connection(config.SQLITE_PATH) as connection:
        rows = connection.execute(
            f"""
            SELECT c.id AS chunk_id, c.version_id, c.document_id, c.document_name, v.nombre AS version_name,
                   c.capitulo_numero, c.articulo_numero, c.articulo_tipo, c.paragrafo_numero, c.inciso_marker,
                   c.location_hint, c.page_start, c.page_end
            FROM chunks c JOIN versions v ON v.id = c.version_id AND v.document_id = c.document_id
            WHERE {' AND '.join(conditions)}
            ORDER BY c.document_name, c.page_start, c.articulo_numero, c.id
            """,
            values,
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        if document and not any(document.casefold() in item[key].casefold()
                                for key in ("document_name", "document_id", "version_name")):
            continue
        if section:
            location = item["location_hint"]
            section_label = re.search(r"\bNumeral\s+(\d+(?:\.\d+)*)(?![\d.])", location, re.I)
            if section not in (procedure_subsection(location), section_label[1] if section_label else None):
                continue
        result.append(item)
    return result


class ManualRetriever:
    """Solo localiza los IDs explícitos dentro del snapshot que recibe del servicio."""

    def __init__(self, config: Settings, ids: list[str]) -> None:
        self.config = config
        self.ids = ids

    def retrieve(self, query: str, authorized_version_ids: list[str], timings: dict) -> RetrievalResult:
        with elapsed(timings, "manual_lookup_ms"):
            rows = {row["chunk_id"]: row for row in list_chunks(
                self.config, ids=self.ids, version_ids=authorized_version_ids,
            )}
        chunks = [
            RetrievedChunk(cid, rows[cid]["version_id"], 0.0, {"origin": "manual"}, "", rows[cid]["location_hint"])
            for cid in dict.fromkeys(self.ids) if cid in rows
        ]
        return RetrievalResult(
            chunks[0].version_id if chunks else None, "Contexto manual", chunks=chunks,
            candidates=chunks, seeds=chunks, rankings={"manual": chunks},
        )


def automatic_retriever(config: Settings, **kwargs) -> NormativeRetriever:
    return NormativeRetriever(
        db_path=config.SQLITE_PATH, qdrant_url=config.QDRANT_URL, collection_name=config.QDRANT_COLLECTION,
        ollama_base_url=config.OLLAMA_BASE_URL, embed_model_name=config.EMBED_MODEL,
        top_k=config.RAG_TOP_K, min_score=config.RAG_MIN_SCORE, expansion_units=config.RAG_EXPANSION_UNITS,
        max_expanded_chunks=config.RAG_MAX_EXPANDED_CHUNKS, **kwargs,
    )


def diagnose(
    config: Settings, question: str, *, chunk_ids: list[str] | None = None, prompt: str | None = None,
    retriever=None, provider=None, embedding_strategy: str | None = None,
    private_snapshot: Path | None = None, history: list[HistoryMessage] | None = None,
) -> dict:
    if private_snapshot is not None and (
        Path(config.SQLITE_PATH) != private_snapshot or private_snapshot.stat().st_mode & 0o777 != 0o600
        or private_snapshot.parent.stat().st_mode & 0o777 != 0o700
        or Path(config.DATA_DIR).parent != private_snapshot.parent
    ):
        raise ValueError("La persistencia de evaluación requiere el snapshot y DATA_DIR privados.")
    generator = NormativeGenerator(
        config=config, provider=provider, capture_request=True,
        **({"system_prompt": prompt} if prompt is not None else {}),
    )
    manual = chunk_ids is not None
    if manual:
        retriever = ManualRetriever(config, chunk_ids)
    saved: list[QueryTrace] = []
    retriever = retriever or automatic_retriever(config)
    service = RAGService(retriever=retriever, generator=generator,
                         db_path=config.SQLITE_PATH, trace_sink=saved.append if private_snapshot is None else None,
                         retry_generation=private_snapshot is not None)
    result = service.query(
        question, history=history,
        history_fingerprint=corpus_fingerprint(authorized_versions(config.SQLITE_PATH)) if history else None,
    )
    trace = saved[0] if private_snapshot is None else get_trace(result.trace_id, private_snapshot)
    if trace is None:
        raise RuntimeError("La consulta de evaluación no tiene una traza persistida.")
    diagnostics = json.loads(trace.diagnostics_json)
    context = json.loads(trace.context_chunks_json)
    retrieved = json.loads(trace.retrieved_chunks_json)
    retrieval = diagnostics["retrieval"]
    generation = diagnostics["generation"]
    delivered = bool(generation.get("input_tokens")) or bool(
        generation.get("provider_response", {}).get("done")
    )
    sent_ids = {chunk["chunk_id"] for chunk in context} if generation.get("request") else set()
    discard_keys = (
        "outside_initial_limit", "omitted_by_expansion", "omitted_by_count", "omitted_by_budget",
        "omitted_as_duplicate", "unverified_chunks",
    )
    discarded = {
        cid: reason for reason in discard_keys for cid in retrieval.get(reason, []) if cid not in sent_ids
    }
    missing = []
    if manual:
        for cid in dict.fromkeys(chunk_ids):
            if cid not in sent_ids:
                reason = discarded.get(cid, "no_autorizado_o_inexistente" if "manual" in retrieval.get("rankings", {}) else "sin_generacion")
                missing.append({"chunk_id": cid, "reason": reason})
                discarded[cid] = reason
        diagnostics["timings_ms"]["retrieval_ms"] = 0.0
    complete = delivered and not missing and sent_ids == set(chunk_ids or [])
    strategy = embedding_strategy or (
        STRATEGY if config.QDRANT_COLLECTION == config.QDRANT_EXPERIMENT_COLLECTION else "original"
    )
    ids = {item["chunk_id"] for item in [*retrieved, *context]}
    ids.update(retrieval.get("expanded_chunks", []))
    ids.update(retrieval.get("omitted_by_expansion", []))
    for ranking in retrieval.get("rankings", {}).values():
        ids.update(item["chunk_id"] for item in ranking)
    rows = snapshot(config.SQLITE_PATH, result.authorized_versions) if ids else []
    representations = contextualize(rows, config.EMBED_CONTEXT_MAX_BYTES) if strategy == STRATEGY else {}
    stored = {}
    lookup_error = None
    if ids and strategy == STRATEGY and hasattr(retriever, "embedding_payloads"):
        try:
            stored = retriever.embedding_payloads(ids, result.authorized_versions)
        except Exception as exc:
            lookup_error = type(exc).__name__
    vector_inputs = {}
    for row in rows:
        cid = row["id"]
        if cid in ids:
            payload = stored.get(cid, {})
            if payload.get("embedding_strategy") == STRATEGY and isinstance(payload.get("embedding_text"), str):
                vector_inputs[cid] = {
                    "text": row["texto"], "embedding_text": payload["embedding_text"],
                    "sources": payload.get("embedding_context_sources", {}),
                    "limitations": payload.get("embedding_context_limitations", []),
                    "max_added_bytes": payload.get("embedding_context_max_bytes"), "provenance": "qdrant",
                }
            elif cid in representations:
                vector_inputs[cid] = {**asdict(representations[cid]), "provenance": "reconstructed"}
            else:
                vector_inputs[cid] = {"text": row["texto"], "embedding_text": row["texto"],
                                      "sources": {}, "limitations": [], "provenance": "original_sqlite"}
    report = {
        "question": question, "mode": "manual" if manual else "rag",
        "collection": config.QDRANT_COLLECTION, "embedding_strategy": strategy,
        "indexed_inputs": vector_inputs, "contract": generator.contract,
        "embedding_payload_lookup_error": lookup_error,
        "backend_response": {**asdict(result), "abstained": result.abstained,
                             "clarification_needed": result.clarification_needed},
        "execution_status": trace.execution_status,
        "configuration": diagnostic_configuration(config),
        "temperature": 0,
        "prompt_id": generator.prompt_id, "provider": diagnostics["provider"], "model": diagnostics["model"],
        "authorized_snapshot": json.loads(trace.authorized_versions_json),
        "requested_chunks": chunk_ids, "retrieved_chunks": retrieved, "selection": retrieval,
        "discarded": discarded, "context": context, "context_delivery_confirmed": delivered,
        "manual_context_complete": complete if manual else None,
        "manual_missing": missing, "response": result.answer, "status": result.status.value,
        "abstention_reason": result.abstention_reason, "unanswered_parts": result.unanswered_parts,
        "citations": [asdict(citation) for citation in result.citations],
        "generation": generation, "verification": diagnostics["verification"],
        "contextualization": diagnostics["contextualization"], "timings_ms": diagnostics["timings_ms"],
        "error": trace.error_message,
    }
    return sanitize(report, diagnostic_secrets(config))



_NATURAL_FORMAT = """\
Responde en texto natural. Usa los mismos estados de fondo: respuesta completa, parcial,
evidencia insuficiente o fuera de alcance. Identifica las fuentes de cada afirmación con sus REF.
En una respuesta parcial, indica solo los puntos originales que siguen sin respaldo.
Si no puedes responder ningún punto, explica brevemente el motivo sin citas. Entrega solo la
respuesta final, sin JSON ni pasos de razonamiento.
"""


def diagnose_natural(config: Settings, question: str, chunk_ids: list[str], provider=None) -> dict:
    """Compara interpretación con las mismas fuentes, fuera del servicio público."""
    if config.RAG_GENERATION_CONTRACT != "legacy" or config.RAG_VERIFICATION_ENABLED:
        raise ValueError("El modo natural usa instrucciones legacy y una sola inferencia.")
    question = question.strip()
    if not 3 <= len(question) <= 1000:
        raise ValueError("La consulta debe tener entre 3 y 1000 caracteres.")
    generator = NormativeGenerator(config=config, provider=provider)
    start = perf_counter()
    timings: dict[str, float] = {}
    versions = [v.id for v in authorized_versions(config.SQLITE_PATH)]
    retrieved = ManualRetriever(config, chunk_ids).retrieve(question, versions, timings)
    evidence = load_evidence(retrieved.chunks, versions, config.SQLITE_PATH)
    selection = generator.select_context(question, evidence)
    chunks = selection.chunks
    if [c.chunk_id for c in chunks] != list(dict.fromkeys(chunk_ids)) or not chunks:
        raise ValueError("El contexto manual solicitado debe estar completo y autorizado.")
    prompt = generator._prompt(question, chunks, selection.incomplete_units)
    system = generator.system_prompt.split("Devuelve JSON", 1)[0] + _NATURAL_FORMAT
    method, count = token_counter(config, generator.provider.provider_name)
    estimated = count(prompt) + count(system)
    metrics = {"estimation_method": method, "estimated_message_tokens": estimated}
    response = ""
    failure = None
    if estimated > generator.input_selection_limit:
        failure = {"code": "token_budget", "reason": "La solicitud natural supera el presupuesto."}
    else:
        request = GenerationRequest(system, prompt, None, config.RAG_CONTEXT_TOKENS,
                                    config.RAG_OUTPUT_TOKENS, capture=metrics)
        try:
            response = complete_request(generator.provider, request, timings, metrics, "generation_ms")
        except GenerationError as exc:
            failure = {"code": exc.code, "reason": str(exc)}
    return sanitize({
        "question": question, "mode": "manual", "format": "natural", "validated": False,
        "model": config.LLM_MODEL, "temperature": 0, "configuration": diagnostic_configuration(config),
        "context": [{"chunk_id": c.chunk_id, "reference": ref, "text": c.text}
                    for ref, c in context_references(chunks).items()],
        "status": "technical_error" if failure else "diagnostic_text",
        "response": response, "generation": metrics, "technical_failure": failure,
        "timings_ms": {**timings, "total_ms": (perf_counter() - start) * 1000},
    }, diagnostic_secrets(config))


def diagnostic_secrets(config: Settings) -> set[str]:
    configured = (config.ADMIN_API_KEY, config.GOOGLE_API_KEY.get_secret_value(),
                  config.OPENROUTER_API_KEY.get_secret_value())
    environment = (value for key, value in os.environ.items()
                   if re.search(r"(?:PASSWORD|SECRET|API_KEY|ACCESS_TOKEN)$", key, re.I))
    return {value for value in (*configured, *environment) if value}


def diagnostic_configuration(config: Settings) -> dict:
    return {key: value for key, value in config.model_dump().items()
            if key.startswith(("RAG_", "EMBED_"))
            or key in {"LLM_MODEL", "LLM_PROVIDER", "LLM_TIMEOUT_SECONDS", "LLM_THINKING"}}


def read_bank(path: Path) -> list[dict]:
    bank = json.loads(path.read_text(encoding="utf-8"))
    ids = set()
    if not isinstance(bank, list) or not bank:
        raise ValueError("El banco debe ser una lista JSON con casos.")
    for row in bank:
        if (not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip()
                or row["id"] in ids or not isinstance(row.get("pregunta"), str)
                or not 3 <= len(row["pregunta"].strip()) <= 1000):
            raise ValueError("Cada caso debe tener id único y pregunta de 3 a 1000 caracteres.")
        if "fragmentos" in row and (not isinstance(row["fragmentos"], list) or not row["fragmentos"]
                or any(not isinstance(cid, str) or not cid for cid in row["fragmentos"])):
            raise ValueError("fragmentos debe ser una lista no vacía de IDs.")
        ids.add(row["id"])
    return bank

def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", type=Path, help="SQLite local")
    cli.add_argument("--salida", type=Path, help="Exportar JSON")
    modes = cli.add_subparsers(dest="mode", required=True)
    listing = modes.add_parser("listar")
    for name in ("documento", "version", "paragrafo", "literal", "numeral"):
        listing.add_argument(f"--{name}")
    location = listing.add_mutually_exclusive_group()
    for name in ("articulo", "actividad"):
        location.add_argument(f"--{name}", type=int)
    for mode in ("rag", "manual", "lote"):
        run = modes.add_parser(mode)
        if mode == "lote":
            run.add_argument("banco", type=Path)
        else:
            run.add_argument("pregunta")
        run.add_argument("--modelo", choices=("qwen2.5:7b", "qwen3:8b"))
        run.add_argument("--thinking", choices=("default", "off", "on"))
        run.add_argument("--timeout", type=float)
        run.add_argument("--formato", choices=("estructurado", "natural"), default="estructurado")
        run.add_argument("--perfil", choices=("actual", "base"), default="actual")
        run.add_argument("--prompt", type=Path)
        run.add_argument("--contrato", choices=("legacy", "compact", "corrected", "natural_cited"))
        run.add_argument("--matriz", choices=("A", "E", "F", "H1", "H2"))
        run.add_argument("--verificacion", choices=("activada", "desactivada"))
        run.add_argument("--embeddings", choices=("original", "contextual"))
        run.add_argument("--coleccion", help="Nombre alternativo de la colección del perfil elegido")
        run.add_argument("--top-k", type=int)
        run.add_argument("--max-contexto", type=int)
        run.add_argument("--estimacion", choices=("bytes", "qwen2"))
        run.add_argument("--unidades-expansion", type=int)
        run.add_argument("--max-expandidos", type=int)
        run.add_argument("--ventana", type=int)
        run.add_argument("--salida-tokens", type=int)
        run.add_argument("--reserva-plantilla", type=int)
        run.add_argument("--min-score", type=float)
        if mode == "manual":
            run.add_argument("--chunk", action="append", required=True)
    return cli


def main(argv: list[str] | None = None) -> int:
    cli = parser()
    args = cli.parse_args(argv)
    overrides = BASE_OPTIONS.copy() if getattr(args, "perfil", None) == "base" else {}
    for arg, setting in (
        ("db", "SQLITE_PATH"), ("top_k", "RAG_TOP_K"), ("max_contexto", "RAG_MAX_CONTEXT_CHUNKS"),
        ("estimacion", "RAG_TOKEN_ESTIMATION"), ("unidades_expansion", "RAG_EXPANSION_UNITS"),
        ("max_expandidos", "RAG_MAX_EXPANDED_CHUNKS"), ("ventana", "RAG_CONTEXT_TOKENS"),
        ("salida_tokens", "RAG_OUTPUT_TOKENS"), ("reserva_plantilla", "RAG_TEMPLATE_RESERVE_TOKENS"),
        ("min_score", "RAG_MIN_SCORE"), ("modelo", "LLM_MODEL"), ("thinking", "LLM_THINKING"),
        ("timeout", "LLM_TIMEOUT_SECONDS"),
    ):
        value = getattr(args, arg, None)
        if value is not None:
            overrides[setting] = str(value) if arg == "db" else value
    if args.mode != "listar":
        if args.matriz:
            if (args.perfil != "actual" or args.contrato or args.verificacion
                    or args.embeddings == "contextual" or args.prompt):
                cli.error("Usa --matriz con el perfil actual, embeddings originales y su propio contrato y prompt.")
            if settings.LLM_PROVIDER.strip().lower() in {"gemini", "openrouter"}:
                cli.error("Las matrices históricas requieren LLM_PROVIDER=ollama.")
            args.embeddings = "original"
            args.contrato = (
                "natural_cited" if args.matriz in {"H1", "H2"} else "legacy" if args.matriz == "A" else "corrected"
            )
            if args.matriz in {"H1", "H2"}:
                model, thinking = ("qwen3:8b", "off") if args.matriz == "H2" else ("qwen2.5:7b", "default")
                if args.modelo not in (None, model) or args.thinking not in (None, thinking):
                    cli.error("H1 y H2 tienen un modelo y un ajuste Thinking fijos.")
                overrides.update(LLM_MODEL=model, LLM_THINKING=thinking)
            args.verificacion = "activada" if args.matriz == "F" else "desactivada"
        if args.verificacion:
            overrides["RAG_VERIFICATION_ENABLED"] = args.verificacion == "activada"
        args.embeddings = args.embeddings or settings.RAG_EMBEDDING_STRATEGY
        overrides["RAG_EMBEDDING_STRATEGY"] = args.embeddings
        if args.contrato or args.perfil == "base":
            overrides["RAG_GENERATION_CONTRACT"] = args.contrato or "legacy"
        if args.coleccion:
            overrides["QDRANT_COLLECTION"] = args.coleccion
        elif args.embeddings == "contextual":
            overrides["QDRANT_COLLECTION"] = settings.QDRANT_EXPERIMENT_COLLECTION
        if args.embeddings == "contextual" and overrides["QDRANT_COLLECTION"] == settings.QDRANT_COLLECTION:
            cli.error("Selecciona una colección experimental distinta de producción.")
        if args.perfil == "base" and args.contrato != "legacy" and args.prompt is None:
            cli.error("El prompt histórico corresponde al contrato legacy. Usa --perfil actual para la matriz A–D.")
    try:
        config = Settings(**{**settings.model_dump(), **overrides})
        if not Path(config.SQLITE_PATH).is_file():
            raise ValueError("La base SQLite indicada no existe.")
        if args.salida and args.salida.resolve() == Path(config.SQLITE_PATH).resolve():
            raise ValueError("La salida JSON debe ser un archivo distinto de SQLite.")
        if args.mode == "listar":
            result = list_chunks(
                config, document=args.documento, version=args.version, article=args.articulo,
                paragraph=args.paragrafo, literal=args.literal, section=args.numeral, activity=args.actividad,
            )
        else:
            if args.mode == "lote" and args.salida and args.salida.resolve() == args.banco.resolve():
                raise ValueError("La salida debe ser distinta del banco.")
            path = args.prompt or (BASE_PROMPT if args.perfil == "base" else None)
            prompt = path.read_text(encoding="utf-8") if path else None
            bank = read_bank(args.banco) if args.mode == "lote" else [
                {"id": None, "pregunta": args.pregunta, "fragmentos": getattr(args, "chunk", None)}
            ]
            if args.formato == "natural" and (prompt is not None or any(not row.get("fragmentos") for row in bank)):
                raise ValueError("El modo natural requiere fragmentos manuales y el prompt legacy estándar.")
            reports = []
            for row in bank:
                question, ids = row["pregunta"], row.get("fragmentos")
                try:
                    if args.formato == "natural":
                        item = diagnose_natural(config, question, ids)
                    else:
                        item = diagnose(config, question, chunk_ids=ids, prompt=prompt,
                                        embedding_strategy=STRATEGY if args.embeddings == "contextual" else "original")
                except ValueError as exc:
                    if args.mode != "lote":
                        raise
                    item = {"status": "technical_error", "validated": False, "error": str(exc)}
                reports.append({"id": row["id"], **item} if args.mode == "lote" else item)
                if args.mode == "lote" and args.salida:
                    save_report(args.salida, reports)
            result = reports if args.mode == "lote" else reports[0]
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.salida:
        save_report(args.salida, result)
        print(f"Resultado guardado en {args.salida}")
    else:
        print(rendered)
    if (isinstance(result, dict) and result.get("status") == "technical_error"
            or args.mode == "lote" and any(row["status"] == "technical_error" for row in result)):
        return 1
    if args.mode == "manual" and result.get("manual_context_complete") is False:
        return 2
    if args.mode == "lote" and any(row.get("manual_context_complete") is False for row in result):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
