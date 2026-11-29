"""Ejecuta un banco institucional independiente y exporta evidencia para revisión humana."""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import tempfile
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

from normativa.config import Settings, settings
from scripts.diagnosticar_rag import diagnose, diagnostic_configuration, save_report

BANK_SIZES = {"directora": 10, "definitiva": 30}
HUMAN_FIELDS = (
    "pertinencia_fragmentos", "fidelidad_normativa", "cobertura", "exactitud_citas",
    "separacion_versiones", "correccion_premisa", "abstencion", "evaluacion_error_tecnico",
    "evaluacion_tiempo", "observaciones",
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


def evaluate(
    config: Settings, cases: list[dict[str, str]], run: Callable = diagnose,
) -> list[dict]:
    results = []
    for case in cases:
        configuration = {
            **diagnostic_configuration(config), "QDRANT_COLLECTION": config.QDRANT_COLLECTION,
        }
        row = {
            "id": case["id"], "pregunta": case["pregunta"], "configuracion": configuration,
            "modelo": config.LLM_MODEL, "prompt_id": None, "contrato": config.RAG_GENERATION_CONTRACT,
            "version_principal": None, "versiones_autorizadas": [], "versiones_evidencia": [],
            "fragmentos_recuperados": [], "contexto_preparado": [], "fragmentos_en_solicitud": [],
            "entrega_confirmada": False, "respuesta_original": None, "respuesta_final": None,
            "citas": [], "estado": "technical_error", "error_tecnico": None,
            "tokens": {}, "tiempos_ms": {}, "traza": None,
        }
        try:
            report = run(config, case["pregunta"])
            backend, generation = report["backend_response"], report["generation"]
            failure = report["execution_status"] == "error"
            row.update(
                prompt_id=report.get("prompt_id"), contrato=report["contract"],
                modelo=report.get("model") or config.LLM_MODEL,
                version_principal=backend.get("version_id"),
                versiones_autorizadas=report["authorized_snapshot"],
                versiones_evidencia=sorted({c["version_id"] for c in report["citations"]}),
                fragmentos_recuperados=report["retrieved_chunks"], contexto_preparado=report["context"],
                fragmentos_en_solicitud=report["context"] if generation.get("request") else [],
                entrega_confirmada=report["context_delivery_confirmed"],
                respuesta_original=generation.get("raw_content"), respuesta_final=report["response"],
                citas=report["citations"], estado=report["status"],
                error_tecnico=({"mensaje": report["error"], "validacion": generation.get("validation")}
                               if failure else None),
                tokens={key: generation.get(key) for key in ("input_tokens", "output_tokens")},
                tiempos_ms=report["timings_ms"], traza=backend.get("trace_id"),
            )
        except Exception as exc:
            row["error_tecnico"] = {"tipo": type(exc).__name__, "mensaje": "Fallo del diagnóstico por caso."}
        results.append({**row, **dict.fromkeys(HUMAN_FIELDS, "")})
    return results


def write_reports(output: Path, kind: str, rows: list[dict]) -> None:
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    save_report(output / "resultados.json", {"banco": kind, "casos": rows})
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
    args = parser.parse_args()
    try:
        cases = load_bank(args.archivo, BANK_SIZES[args.banco])
        if args.salida.exists():
            raise ValueError("El directorio de salida debe ser nuevo.")
        if (
            (settings.LLM_PROVIDER, settings.LLM_MODEL, settings.EMBED_MODEL, settings.RAG_GENERATION_CONTRACT,
             settings.RAG_EMBEDDING_STRATEGY, settings.RAG_VERIFICATION_ENABLED, settings.LLM_THINKING)
            != ("ollama", "qwen2.5:7b", "bge-m3", "legacy", "original", False, "default")
            or settings.QDRANT_COLLECTION == settings.QDRANT_EXPERIMENT_COLLECTION
        ):
            raise ValueError("El ejecutor requiere la configuración local A del proyecto.")
        if not local_endpoint(settings.OLLAMA_BASE_URL, "ollama") or not local_endpoint(settings.QDRANT_URL, "qdrant"):
            raise ValueError("Ollama y Qdrant deben apuntar a servicios locales.")
        with tempfile.TemporaryDirectory(prefix="normativa-banco-") as temporary:
            snapshot = Path(temporary) / "corpus.db"
            source = Path(settings.SQLITE_PATH).resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(source, uri=True)) as database, closing(sqlite3.connect(snapshot)) as copy:
                database.backup(copy)
            rows = evaluate(settings.model_copy(update={"SQLITE_PATH": str(snapshot)}), cases)
        write_reports(args.salida, args.banco, rows)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"Banco no ejecutado. {exc}\n")
    return int(any(row["estado"] == "technical_error" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
