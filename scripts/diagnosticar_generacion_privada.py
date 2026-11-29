"""Reproduce consultas autorizadas y conserva solo un diagnóstico saneado."""
from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from normativa.config import settings
from normativa.generation.generator import NormativeGenerator
from normativa.generation.rag_service import RAGService
from scripts.diagnosticar_rag import automatic_retriever, save_report
from scripts.evaluar_banco import local_endpoint


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--traza", required=True, action="append")
    parser.add_argument("--salida", required=True, type=Path)
    parser.add_argument("--confirmar-envio", action="store_true")
    args = parser.parse_args()
    if not args.confirmar_envio:
        parser.error("Confirma el envío autorizado al proveedor mediante --confirmar-envio.")
    if (
        (settings.LLM_PROVIDER, settings.LLM_MODEL, settings.RAG_GENERATION_CONTRACT,
         settings.RAG_VERIFICATION_ENABLED, settings.EMBED_MODEL, settings.RAG_EMBEDDING_STRATEGY)
        != ("gemini", "gemini-3.1-flash-lite", "legacy", False, "bge-m3", "original")
        or not settings.GOOGLE_API_KEY.get_secret_value()
        or not local_endpoint(settings.OLLAMA_BASE_URL, "ollama")
        or not local_endpoint(settings.QDRANT_URL, "qdrant")
    ):
        parser.error("Se requiere Gemini 3.1 Flash-Lite con clave, contrato legacy, BGE-M3 y servicios locales.")
    if args.salida.exists() or not args.salida.parent.is_dir():
        parser.error("La salida debe ser nueva y su directorio debe existir.")

    source = Path(settings.SQLITE_PATH).resolve().as_uri() + "?mode=ro"
    with TemporaryDirectory() as directory:
        path = Path(directory) / "corpus.sqlite"
        with (
            closing(sqlite3.connect(source, uri=True)) as original,
            closing(sqlite3.connect(":memory:")) as snapshot,
        ):
            queries = []
            for trace_id in args.traza:
                row = original.execute("SELECT query FROM traces WHERE id = ?", (trace_id,)).fetchone()
                if row is None or row[0] in queries:
                    parser.error("Cada ID debe corresponder a una consulta existente y distinta.")
                queries.append(row[0])
            original.backup(snapshot)
            snapshot.execute("DELETE FROM traces")
            snapshot.commit()
            snapshot.execute("VACUUM INTO ?", (str(path),))

        config = settings.model_copy(update={"SQLITE_PATH": str(path)})
        records = []
        for trace_id, query in zip(args.traza, queries, strict=True):
            traces = []
            service = RAGService(
                retriever=automatic_retriever(config), db_path=path, trace_sink=traces.append,
                generator=NormativeGenerator(config=config, capture_redacted_response=True),
            )
            result = service.query(query)
            metadata = json.loads(traces[0].diagnostics_json)
            records.append({
                "source_trace_id": trace_id, "status": result.status, "error_kind": result.error_kind,
                "provider": metadata["provider"], "model": metadata["model"],
                "timings_ms": metadata["timings_ms"], "generation": metadata["generation"],
            })
            save_report(args.salida, records)
    print(f"Diagnóstico privado guardado. Consultas reproducidas: {len(records)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
