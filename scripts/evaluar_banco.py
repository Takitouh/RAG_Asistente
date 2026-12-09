"""Ejecuta un banco institucional independiente y exporta evidencia para revisión humana."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from time import monotonic, sleep
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

from scripts.validation_corpus import validation_corpus

from normativa.config import Settings, settings
from normativa.generation.rag_service import authorized_versions
from scripts.diagnosticar_rag import diagnose, diagnostic_configuration, save_report

BANK_SIZES = {"directora": 10, "definitiva": 30}
PROFILES = {"ollama": "qwen2.5:7b", "gemini": "gemini-3.1-flash-lite"}
STABLE_OPTIONS = (
    "RAG_TOP_K", "RAG_MAX_CONTEXT_CHUNKS", "RAG_CONTEXT_TOKENS", "RAG_OUTPUT_TOKENS",
    "RAG_TEMPLATE_RESERVE_TOKENS", "RAG_TOKEN_ESTIMATION", "RAG_EXPANSION_UNITS",
    "RAG_MAX_EXPANDED_CHUNKS", "RAG_MIN_SCORE",
)
RUBRIC_FIELDS = ("respuesta_esperada", "referencias_esperadas", "estados_aceptables", "criterios",
                 "justificacion_actualizacion")
HUMAN_FIELDS = (
    "pertinencia_fragmentos", "fidelidad_normativa", "cobertura", "exactitud_citas",
    "separacion_versiones", "correccion_premisa", "abstencion", "evaluacion_error_tecnico",
    "evaluacion_tiempo", "dictamen_humano", "observaciones",
)


def load_bank(path: Path, expected: int) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".json":
            rows = json.load(stream)
        elif path.suffix.lower() == ".csv":
            reader = csv.DictReader(stream)
            if sorted(reader.fieldnames or []) != ["id", "pregunta"]:
                raise ValueError("El CSV requiere únicamente las columnas id,pregunta.")
            rows = list(reader)
        else:
            raise ValueError("El archivo debe ser CSV o JSON.")
    if not isinstance(rows, list) or len(rows) != expected:
        raise ValueError(f"Este banco exige {expected} consultas.")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "pregunta"}:
            raise ValueError("Cada caso admite únicamente id y pregunta. Use la rúbrica separada.")
        case_id, question = row["id"], row["pregunta"]
        if (
            not isinstance(case_id, str) or not case_id.strip() or case_id != case_id.strip()
            or case_id in ids or not isinstance(question, str) or not 3 <= len(question.strip()) <= 1000
        ):
            raise ValueError("Se requiere un id único y una pregunta de 3 a 1000 caracteres.")
        ids.add(case_id)
    return rows


def load_rubric(path: Path, cases: list[dict[str, str]]) -> dict[str, dict]:
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list):
        raise ValueError("La rúbrica debe ser un arreglo JSON.")
    expected_ids = {case["id"] for case in cases}
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", *RUBRIC_FIELDS}:
            raise ValueError("La rúbrica requiere ID, respuesta, referencias, estados, criterios y justificación.")
        case_id = row["id"]
        if not isinstance(case_id, str) or case_id not in expected_ids or case_id in result:
            raise ValueError("La rúbrica debe tener exactamente un registro por ID del banco.")
        for key in ("respuesta_esperada", "justificacion_actualizacion"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError(f"La rúbrica requiere {key}.")
        criteria, states, references = (row["criterios"], row["estados_aceptables"], row["referencias_esperadas"])
        if not isinstance(criteria, list) or not criteria or any(not isinstance(c, str) or not c.strip() for c in criteria):
            raise ValueError("Cada caso requiere criterios sustantivos.")
        if not isinstance(states, list) or not states or any(
            state not in ("complete", "partial", "insufficient_evidence", "out_of_scope") for state in states
        ):
            raise ValueError("Cada caso requiere estados normativos admisibles.")
        if not isinstance(references, list) or any(
            not isinstance(ref, dict) or set(ref) != {"version_id", "chunk_id", "ubicacion"}
            or any(not isinstance(value, str) or not value.strip() for value in ref.values())
            for ref in references
        ):
            raise ValueError("Cada referencia requiere version_id, chunk_id y ubicación.")
        result[case_id] = {key: row[key] for key in RUBRIC_FIELDS}
    if result.keys() != expected_ids:
        raise ValueError("La rúbrica debe tener exactamente un registro por ID del banco.")
    return result


def verify_rubric_sources(snapshot: Path, rubric: dict[str, dict]) -> None:
    authorized = {version.id for version in authorized_versions(snapshot)}
    with closing(sqlite3.connect(snapshot.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        for case_id, item in rubric.items():
            for ref in item["referencias_esperadas"]:
                pair = (ref["chunk_id"], ref["version_id"], ref["ubicacion"])
                if ref["version_id"] not in authorized or connection.execute(
                    "SELECT 1 FROM chunks WHERE id=? AND version_id=? AND location_hint=?", pair,
                ).fetchone() is None:
                    raise ValueError(f"Referencia {case_id} ausente, modificada o fuera del snapshot autorizado.")


def validate_profile(config: Settings, authorize_gemini: bool) -> None:
    if PROFILES.get(config.LLM_PROVIDER) != config.LLM_MODEL or (
        (config.EMBED_MODEL, config.RAG_GENERATION_CONTRACT, config.RAG_EMBEDDING_STRATEGY,
         config.RAG_VERIFICATION_ENABLED, config.LLM_THINKING)
        != ("bge-m3", "legacy", "original", False, "default")
        or config.QDRANT_COLLECTION == config.QDRANT_EXPERIMENT_COLLECTION
    ):
        raise ValueError("Se requiere un perfil estable de Ollama o Gemini con BGE-M3 y contrato legacy.")
    if any(getattr(config, name) != Settings.model_fields[name].default for name in STABLE_OPTIONS):
        raise ValueError("Se requieren los parámetros estables de recuperación y presupuesto.")
    if not local_endpoint(config.OLLAMA_BASE_URL, "ollama") or not local_endpoint(config.QDRANT_URL, "qdrant"):
        raise ValueError("Ollama y Qdrant deben apuntar a servicios locales.")
    if config.LLM_PROVIDER == "gemini":
        if not authorize_gemini:
            raise ValueError("Gemini requiere autorización explícita mediante --autorizar-gemini.")
        if not config.GOOGLE_API_KEY.get_secret_value().strip():
            raise ValueError("Configura GOOGLE_API_KEY en el backend antes de ejecutar el banco.")


def fingerprint(data: object) -> str:
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def evaluate(
    config: Settings, cases: list[dict[str, str]], run: Callable = diagnose, *,
    interval_seconds: int = 0, checkpoint: Callable | None = None, stop_on_provider_failure: bool = False,
) -> list[dict]:
    configuration = {
        **diagnostic_configuration(config), "QDRANT_COLLECTION": config.QDRANT_COLLECTION,
    }
    results = []
    last_start = None
    for case in cases:
        if last_start is not None:
            sleep(max(0, interval_seconds - (monotonic() - last_start)))
        last_start = monotonic()
        row = {
            "id": case["id"], "pregunta": case["pregunta"], "configuracion": configuration,
            "inicio_utc": datetime.now(timezone.utc).isoformat(),
            "proveedor": None, "proveedor_configurado": config.LLM_PROVIDER,
            "modelo": config.LLM_MODEL, "modelo_reportado": None, "prompt_id": None,
            "contrato": config.RAG_GENERATION_CONTRACT, "aceptado_por_contrato": None,
            "version_principal": None, "versiones_autorizadas": [], "versiones_evidencia": [],
            "fragmentos_recuperados": [], "contexto_preparado": [], "fragmentos_en_solicitud": [],
            "entrega_confirmada": False, "respuesta_original": None, "respuesta_final": None,
            "citas": [], "estado": "technical_error", "error_tecnico": None,
            "tokens": {}, "tiempos_ms": {}, "traza": None, "intentos": [],
        }
        try:
            report = run(config, case["pregunta"])
            backend, generation = report["backend_response"], report["generation"]
            failure = report["execution_status"] == "error"
            validation = generation.get("validation") or {}
            contract_evaluated = validation.get("accepted") is True or validation.get("classification") in {
                "structural_validation", "reference_validation",
            }
            retrieved = [
                {**chunk, "texto": report.get("indexed_inputs", {}).get(chunk["chunk_id"], {}).get("text")}
                for chunk in report["retrieved_chunks"]
            ]
            row.update(
                prompt_id=report.get("prompt_id"), contrato=report["contract"],
                proveedor=report.get("provider"), modelo=report.get("model") or config.LLM_MODEL,
                modelo_reportado=generation.get("reported_model") or generation.get("provider_response", {}).get("model"),
                aceptado_por_contrato=validation.get("accepted") if contract_evaluated else None,
                version_principal=backend.get("version_id"),
                versiones_autorizadas=report["authorized_snapshot"],
                versiones_evidencia=sorted({c["version_id"] for c in report["citations"]}),
                fragmentos_recuperados=retrieved, contexto_preparado=report["context"],
                fragmentos_en_solicitud=report["context"] if generation.get("request") else [],
                entrega_confirmada=report["context_delivery_confirmed"],
                respuesta_original=generation.get("raw_content"), respuesta_final=report["response"],
                citas=report["citations"], estado=report["status"],
                error_tecnico=({
                    "mensaje": report["error"], "validacion": validation or None,
                    "tipo_publico": backend.get("error_kind"),
                    **{key: generation[key] for key in (
                        "provider_http_status", "provider_failure_type", "provider_error_code",
                        "provider_error_status", "provider_finish_reason",
                    ) if key in generation},
                } if failure else None),
                tokens={key: generation.get(key) for key in ("input_tokens", "output_tokens")},
                tiempos_ms=report["timings_ms"], traza=backend.get("trace_id"),
                intentos=generation.get("attempts", []),
            )
        except Exception as exc:
            row["error_tecnico"] = {"tipo": type(exc).__name__, "mensaje": "Fallo del diagnóstico por caso."}
        results.append({**row, **dict.fromkeys(HUMAN_FIELDS, "")})
        if checkpoint is not None:
            checkpoint(results)
        if stop_on_provider_failure and not row["traza"]:
            break
        if stop_on_provider_failure and (row["error_tecnico"] or {}).get("tipo_publico") in {
            "provider_unavailable", "quota", "timeout",
        }:
            break
    return results


def write_reports(output: Path, kind: str, rows: list[dict], fingerprints: dict | None = None) -> None:
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    save_report(output / "resultados.json", {"banco": kind, "huellas": fingerprints or {}, "casos": rows})
    with (output / "resultados.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list))
                else "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
                else value for key, value in row.items()
            })
    (output / "resultados.csv").chmod(0o600)


def local_endpoint(value: str, service: str) -> bool:
    url = urlsplit(value)
    return (
        url.scheme in {"http", "https"} and url.hostname in {"localhost", "127.0.0.1", "::1", service}
        and url.username is None and url.password is None
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("banco", choices=BANK_SIZES)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--salida", required=True, type=Path, help="Directorio local nuevo")
    parser.add_argument("--rubrica", type=Path, help="Rúbrica JSON separada, obligatoria para el banco definitivo")
    parser.add_argument("--autorizar-gemini", action="store_true", help="Confirma el envío autorizado a Gemini")
    parser.add_argument("--pausa-segundos", type=int, default=0, help="Intervalo mínimo entre inicios de consulta")
    parser.add_argument("--registro-intentos", type=Path, help="Archivo privado nuevo para conservar cada primer intento")
    args = parser.parse_args()
    try:
        cases = load_bank(args.archivo, BANK_SIZES[args.banco])
        if args.salida.exists():
            raise ValueError("El directorio de salida debe ser nuevo.")
        if args.banco == "definitiva" and not args.rubrica:
            raise ValueError("El banco definitivo requiere una rúbrica previamente revisada.")
        rubric = load_rubric(args.rubrica, cases) if args.rubrica else None
        validate_profile(settings, args.autorizar_gemini)
        if args.pausa_segundos < 0:
            raise ValueError("La pausa no puede ser negativa.")
        if args.registro_intentos and (args.registro_intentos.exists() or not args.registro_intentos.parent.is_dir()):
            raise ValueError("El registro de intentos debe ser nuevo y su directorio debe existir.")
        with validation_corpus(Path(settings.SQLITE_PATH)) as snapshot:
            if rubric is not None:
                verify_rubric_sources(snapshot, rubric)
            data = snapshot.parent / "data"
            data.mkdir(mode=0o700)
            isolated = settings.model_copy(update={"SQLITE_PATH": str(snapshot), "DATA_DIR": str(data)})
            with closing(sqlite3.connect(snapshot.as_uri() + "?mode=ro", uri=True)) as connection:
                if connection.execute("SELECT EXISTS (SELECT 1 FROM traces)").fetchone()[0]:
                    raise ValueError("El snapshot privado contiene trazas iniciales.")
            checkpoint = (lambda attempts: save_report(args.registro_intentos, attempts)) if args.registro_intentos else None
            rows = evaluate(
                isolated, cases, lambda config, question: diagnose(config, question, private_snapshot=snapshot),
                interval_seconds=args.pausa_segundos, checkpoint=checkpoint, stop_on_provider_failure=True,
            )
            with closing(sqlite3.connect(snapshot.as_uri() + "?mode=ro", uri=True)) as connection:
                persisted = connection.execute("SELECT id FROM traces").fetchall()
                traced = [row["traza"] for row in rows if row["traza"]]
                if len(persisted) != len(traced) or {item[0] for item in persisted} != set(traced):
                    raise ValueError("El número de trazas privadas no corresponde a las consultas ejecutadas.")
        if rubric is not None:
            rows = [{**row, **rubric[row["id"]]} for row in rows]
        write_reports(args.salida, args.banco, rows, {
            "banco_sha256_canonico": fingerprint(cases),
            "rubrica_sha256_canonico": fingerprint(rubric) if rubric is not None else None,
        })
        if len(rows) < len(cases):
            save_report(args.salida / "no_evaluadas.json", [case["id"] for case in cases[len(rows):]])
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"Banco no ejecutado. {exc}\n")
    return int(any(row["estado"] == "technical_error" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
