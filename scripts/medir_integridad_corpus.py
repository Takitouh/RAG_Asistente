"""Calcula huellas de SQLite y puntos Qdrant mediante lecturas del corpus local."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from qdrant_client import QdrantClient

from normativa.config import settings
from scripts.diagnosticar_rag import save_report
from scripts.indexar_contextual import collection_points


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def database_summary(database: Path) -> dict:
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        versions, active_versions, chunks, active_chunks, traces = conn.execute("""
            SELECT count(*), sum(is_active), sum(chunks_count), sum(is_active*chunks_count),
                   (SELECT count(*) FROM traces)
            FROM versions
            """).fetchone()
        agreements = [list(row) for row in conn.execute(
            "SELECT anio, numero_acuerdo, is_active, chunks_count FROM versions WHERE anio IN (2019, 2021)"
        )]
        pdf_hash = sha256(Path("documentos_fuente/reglamentos/reglamento_2021.pdf"))
        match_count = conn.execute("""
            SELECT count(*) FROM documents d JOIN versions v ON v.document_id=d.id
            WHERE v.anio=2021 AND d.file_hash=?
            """, (pdf_hash,)).fetchone()[0]
        articles = conn.execute("""
            SELECT count(DISTINCT articulo_numero) FROM chunks
            WHERE articulo_tipo='reglamento' AND version_id=(SELECT id FROM versions WHERE anio=2021)
            """).fetchone()[0]
        copies = conn.execute("SELECT count(*) FROM documents WHERE file_hash=?", (pdf_hash,)).fetchone()[0]
        return {
            "sqlite_sha256": sha256(database), "versiones": versions, "versiones_activas": active_versions,
            "chunks": chunks, "chunks_activos": active_chunks, "trazas": traces,
            "sqlite_integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "claves_foraneas_validas": not conn.execute("PRAGMA foreign_key_check").fetchall(),
            "reglamentos": agreements, "pdf_2021_sha_coincide": match_count == 1,
            "articulos_2021": articles, "entradas_con_hash_pdf_2021": copies,
        }


def collection_summary(store: QdrantClient, name: str) -> dict:
    points = collection_points(store, name, vectors=True)
    digest = hashlib.sha256()
    for point_id, point in sorted(points.items()):
        digest.update(json.dumps(
            [point_id, point.payload, point.vector], sort_keys=True,
            ensure_ascii=False, separators=(",", ":"),
        ).encode())
    return {"puntos": len(points), "sha256": digest.hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    args = parser.parse_args()
    summary = database_summary(Path(settings.SQLITE_PATH))
    with closing(QdrantClient(url=settings.QDRANT_URL)) as store:
        summary["colecciones"] = {
            name: collection_summary(store, name)
            for name in (settings.QDRANT_COLLECTION, settings.QDRANT_EXPERIMENT_COLLECTION)
        }
    save_report(args.salida, summary)
    print("Huella de SQLite y de ambas colecciones calculada en modo de lectura.")


if __name__ == "__main__":
    main()
