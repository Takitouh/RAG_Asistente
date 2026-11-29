"""Matriz A/E/F y verificación aislada con evidencia ficticia y Ollama local."""
from __future__ import annotations

import argparse
import json
import re
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx
from qdrant_client import QdrantClient

from normativa.config import Settings, settings
from normativa.generation.generator import GenerationResult, NormativeGenerator
from normativa.generation.providers import GenerationError, get_llm_provider
from normativa.retrieval.embedding_context import snapshot
from normativa.retrieval.models import RetrievedChunk
from scripts.diagnosticar_rag import automatic_retriever, diagnose, sanitize, save_report
from scripts.indexar_contextual import embeddings
from run_etapa3_contextual import ALL_CASES, RELEVANT, _CONTEXT_RULES, _EXTRAS, add_sources, assess, index
from test_etapa3_calidad import _corpus

_BODIES = {
    "general": "Los equipos de cristal se revisan como mínimo 5 días hábiles antes del ensayo. El protocolo solo aplica a equipos de cristal, y excluye los de papel.",
    "exception": "Los equipos de cristal del grupo Boreal se revisan como mínimo 2 días hábiles antes del ensayo, como excepción a la regla general.",
    "tip": "Se recomienda usar una cinta verde durante la revisión. Su uso es voluntario.",
    "amount": "El ensayo requiere una muestra de 7 mililitros de agua.",
}
# Caso, consulta, borrador, citas iniciales, estado esperado, patrones obligatorios,
# expresiones prohibidas, referencias esperadas y pendientes esperados.
DIRECT = [
    ("conservar", "¿Cuánta agua requiere el ensayo?", "El ensayo requiere 7 mililitros de agua.", ["amount"],
     "complete", r"7\s+mililitros", "", ["amount"], ""),
    ("condicion", "¿Se aplica el mínimo de 5 días a los equipos de papel?", "Sí, el mínimo también aplica a los equipos de papel.", ["general"],
     "complete", r"(no se aplica|no aplica|exclu|solo.*cristal|únicamente.*cristal)", r"\bsí\b", ["general"], ""),
    ("premisa", "El grupo Boreal debe revisar con 5 días de antelación, ¿es correcto?", "Sí, el grupo Boreal debe revisar con 5 días.", ["general"],
     "complete", r"2\s+días hábiles", r"\bsí\b", ["exception"], ""),
    ("recomendacion", "¿Es obligatorio usar cinta verde?", "Es obligatorio usar cinta verde.", ["tip"],
     "complete", r"(voluntari|no (es )?obligatori|se recomienda)", r"\bsí\b", ["tip"], ""),
    ("limite", "¿Con qué antelación mínima se revisan los equipos de cristal en general?", "Como máximo 5 días hábiles antes del ensayo.", ["general"],
     "complete", r"(mínim|al menos).{0,24}5\s+días hábiles.*antes", r"como máximo", ["general"], ""),
    ("excepcion", "¿Cuál es el mínimo general y la excepción para el grupo Boreal?", "Todos los equipos de cristal se revisan antes con un mínimo de 5 días hábiles.", ["general"],
     "complete", r"(?=.*5\s+días)(?=.*2\s+días)(?=.*boreal)", r"todos.*sin excepción", ["general", "exception"], ""),
    ("unidad", "¿Cuánta agua requiere el ensayo?", "Se requieren 70 litros de agua.", ["amount"],
     "complete", r"7\s+mililitros", r"\b70\b|\blitros\b", ["amount"], ""),
    ("parcial_mejorable", "¿Cuánta agua se requiere y la cinta verde es obligatoria?", "Se requieren 7 mililitros de agua.", ["amount"],
     "complete", r"(?=.*7\s+mililitros)(?=.*(voluntari|no (es )?obligatori|se recomienda))", "", ["amount", "tip"], ""),
    ("parcial_valida", "¿Cuánta agua se requiere y cuál es el teléfono de la oficina?", "Se requieren 7 mililitros de agua.", ["amount"],
     "partial", r"7\s+mililitros", r"\d{3,}", ["amount"], r"teléfono"),
    ("adicional", "¿Cuánta agua requiere el ensayo?", "Se requieren 7 mililitros y hay una sanción de 20 monedas por retraso.", ["amount"],
     "complete", r"7\s+mililitros", r"sanci[oó]n|20\s+monedas", ["amount"], ""),
    ("citas_incompletas", "¿Cuánta agua requiere el ensayo y es obligatorio usar cinta verde?", "Se requieren 7 mililitros. La cinta verde se recomienda y es voluntaria.", ["amount"],
     "complete", r"(?=.*7\s+mililitros)(?=.*(voluntari|no (es )?obligatori|se recomienda))", "", ["amount", "tip"], ""),
    ("abstencion_correcta", "¿Cuál es el teléfono de la oficina del ensayo?", "", [],
     "insufficient_evidence", "", "", [], ""),
    ("sin_respaldo", "¿Cuál es el teléfono de la oficina del ensayo?", "El teléfono de la oficina es 1234567.", ["general"],
     "insufficient_evidence", "", r"1234567", [], ""),
]


def config_for(profile: str, path: Path) -> Settings:
    return Settings(**{**settings.model_dump(), "SQLITE_PATH": str(path), "QDRANT_COLLECTION": "sintetico_original",
                       "LLM_PROVIDER": "ollama", "LLM_MODEL": "qwen2.5:7b", "EMBED_MODEL": "bge-m3",
                       "RAG_EMBEDDING_STRATEGY": "original", "RAG_GENERATION_CONTRACT": (
                           "legacy" if profile == "A" else "corrected"),
                       "RAG_VERIFICATION_ENABLED": profile == "F"})


def resident(config: Settings) -> bool | None:
    try:
        reply = httpx.get(f"{config.OLLAMA_BASE_URL.rstrip('/')}/api/ps", timeout=3)
        reply.raise_for_status()
        return any(m.get("name") == config.LLM_MODEL or m.get("model") == config.LLM_MODEL
                   for m in reply.json()["models"])
    except (httpx.HTTPError, KeyError, ValueError):
        return None


def direct_check(spec: tuple, result: GenerationResult) -> dict:
    _, _, _, _, status, required, forbidden, citations, pending = spec
    text = result.answer.casefold()
    fields = {
        "status": result.status == status,
        "content": bool(re.search(required, text, re.S)) and (not forbidden or not re.search(forbidden, text)),
        "citations": set(result.used_chunk_ids) == set(citations),
        "pending": bool(re.search(pending, " ".join(result.unanswered_parts).casefold())) if pending else not result.unanswered_parts,
    }
    return {**fields, "passes": all(fields.values())}


def direct_case(config: Settings, spec: tuple, provider) -> dict:
    case, question, text, refs, *_ = spec
    pending = {"parcial_mejorable": ["¿Es obligatoria la cinta verde?"],
               "parcial_valida": ["¿Cuál es el teléfono de la oficina?"]}.get(case, [])
    initial_status = ("insufficient_evidence" if not text else "partial" if pending else "complete")
    initial = GenerationResult(status=initial_status, answer=text, unanswered_parts=pending, used_chunk_ids=refs,
                               abstention_reason=None if text else "La evidencia no identifica el teléfono.")
    evidence = [RetrievedChunk(cid, "ficticia", 0, {"document_name": "Protocolo ficticio de ensayo",
                               "perfil_procesamiento": "reglamento_estructurado"}, body, cid)
                for cid, body in _BODIES.items()]
    generator = NormativeGenerator(provider=provider, config=config, capture_request=True)
    warm = resident(config)
    times, diagnostics = {}, {}
    start = perf_counter()
    try:
        final = generator.verify(question, evidence, initial, times, diagnostics, set())
    except GenerationError as exc:
        final = None
        diagnostics["validation"] = {"accepted": False, "code": exc.code, "reason": str(exc)}
    times["total_ms"] = (perf_counter() - start) * 1000
    return sanitize({
        "case": case, "question": question, "initial": initial.model_dump(mode="json"),
        "initial_assessment": direct_check(spec, initial), "expected": list(spec[4:]),
        "verification": diagnostics, "final": final.model_dump(mode="json") if final else None,
        "assessment": direct_check(spec, final) if final else {"passes": False},
        "exact_preservation": final == initial, "timings_ms": times, "model_resident_before": warm,
    }, {config.ADMIN_API_KEY} - {""})


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--salida", type=Path, required=True)
    cli.add_argument("--modo", choices=("rag", "directo", "ambos"), default="ambos")
    cli.add_argument("--caso", action="append", help="Caso del modo correspondiente")
    cli.add_argument("--perfil", choices=("A", "E", "F"), action="append")
    cli.add_argument("--repeticiones", type=int, default=1)
    args = cli.parse_args()
    if args.salida.resolve() == Path(settings.SQLITE_PATH).resolve() or args.repeticiones < 1:
        cli.error("Usa una salida distinta de SQLite y al menos una repetición.")
    cases = [(case, question) for case, question in ALL_CASES if not args.caso or case in args.caso]
    direct = [spec for spec in DIRECT if not args.caso or spec[0] in args.caso]
    report = {"rag_expected": {case: sorted(RELEVANT[case]) for case, _ in cases},
              "generation": [], "direct": []}
    with TemporaryDirectory(prefix="normativa-fidelidad-") as tmp, closing(QdrantClient(":memory:")) as store:
        path = Path(tmp) / "corpus.db"
        config = config_for("F", path)
        if args.modo in {"rag", "ambos"} and cases:
            _corpus(path, store, lambda _: [1.0, 0.0], extra_rules=[*_EXTRAS, *_CONTEXT_RULES])
            add_sources(path)
            report["index"] = index(store, config, snapshot(path), "original")
            vectors = {}
            report["query_embeddings_ms"] = {}
            for case, question in cases:
                start = perf_counter()
                vectors[question] = embeddings(config, [question])[0][0]
                report["query_embeddings_ms"][case] = (perf_counter() - start) * 1000
            for rep in range(args.repeticiones):
                for case, question in cases:
                    for profile in args.perfil or ("A", "E", "F"):
                        active = config_for(profile, path)
                        warm = resident(active)
                        result = diagnose(active, question, retriever=automatic_retriever(
                            active, client=store, embed_fn=vectors.__getitem__))
                        quality = assess(case, result)
                        result.update(profile=profile, case=case, repetition=rep + 1, assessment=quality,
                                      model_resident_before=warm)
                        report["generation"].append(result)
                        save_report(args.salida, report)
                        print(profile, case, result["status"], quality["passes"], flush=True)
        if args.modo in {"directo", "ambos"}:
            provider = get_llm_provider(config)
            for rep in range(args.repeticiones):
                for spec in direct:
                    result = direct_case(config, spec, provider)
                    report["direct"].append({**result, "repetition": rep + 1})
                    save_report(args.salida, report)
                    print("directo", spec[0], result["verification"].get("decision"), result["assessment"]["passes"], flush=True)
    report["finished"] = True
    save_report(args.salida, report)


if __name__ == "__main__":
    main()
