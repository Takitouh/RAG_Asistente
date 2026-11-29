"""Construye y verifica el índice contextualizado local de forma reanudable."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import tempfile
from contextlib import closing
from math import isfinite
from pathlib import Path
from time import perf_counter

import httpx
from qdrant_client import QdrantClient, models

from normativa.config import Settings, settings
from normativa.retrieval.embedding_context import STRATEGY, contextualize, snapshot
from normativa.retrieval.indexer import QdrantCorpusIndexer

DIMENSION = 1024
FILTER_FIELDS = ("version_id", "family_id", "categoria_id")


def embeddings(config: Settings, texts: list[str]) -> tuple[list[list[float]], int | None]:
    response = httpx.post(
        f"{config.OLLAMA_BASE_URL.rstrip('/')}/api/embed",
        json={"model": config.EMBED_MODEL, "input": texts, "truncate": False},
        timeout=120,
    )
    response.raise_for_status()
    data = response.json()
    vectors = data["embeddings"]
    if len(vectors) != len(texts) or any(
        len(vector) != DIMENSION or not all(isfinite(value) for value in vector) for vector in vectors
    ):
        raise ValueError("Ollama devolvió una dimensión, cantidad o valor no válido.")
    return vectors, data.get("prompt_eval_count")


def collection_points(client: QdrantClient, name: str, *, vectors: bool = False) -> dict[str, models.Record]:
    result = {}
    offset = None
    while True:
        points, offset = client.scroll(name, limit=128, offset=offset, with_payload=True, with_vectors=vectors)
        result.update((str(point.id), point) for point in points)
        if offset is None:
            return result


def vector_config(client: QdrantClient, name: str) -> models.VectorParams:
    info = client.get_collection(name)
    vectors = info.config.params.vectors
    if not isinstance(vectors, models.VectorParams) or vectors.size != DIMENSION or vectors.distance != models.Distance.COSINE:
        raise ValueError(f"{name} debe tener un vector Cosine de {DIMENSION} dimensiones.")
    return vectors


def build(config: Settings, client: QdrantClient, *, verify_only: bool = False, batch_size: int = 16) -> int:
    start = perf_counter()
    source, target = config.QDRANT_COLLECTION, config.QDRANT_EXPERIMENT_COLLECTION
    aliases = {alias.alias_name for alias in client.get_aliases().aliases}
    if source == target or target in aliases or target == settings.QDRANT_COLLECTION:
        raise ValueError("El destino experimental debe ser una colección distinta de producción y de sus alias.")

    vectors = vector_config(client, source)
    rows = snapshot(config.SQLITE_PATH)
    if not rows:
        raise ValueError("SQLite no contiene chunks indexables.")
    representations = contextualize(rows, config.EMBED_CONTEXT_MAX_BYTES)
    production = collection_points(client, source)
    expected = {}
    for row in rows:
        point_id = QdrantCorpusIndexer.generate_point_id(row["version_id"], row["id"])
        point = production.get(point_id)
        payload = (point.payload or {}) if point is not None else {}
        required = {"chunk_id": row["id"], "text": row["texto"], **{
            key: row[key] for key in (
                "version_id", "document_id", "document_name", "family_id", "categoria_id", "location_hint",
                "page_start", "page_end", "capitulo_numero", "capitulo_romano", "capitulo_titulo",
                "articulo_numero", "articulo_ordinal", "articulo_tipo", "paragrafo_numero", "inciso_marker",
            )
        }}
        if any(key not in payload or payload[key] != value for key, value in required.items()):
            raise ValueError(f"Payload de producción incoherente para {row['id']}.")
        representation = representations[row["id"]]
        expected[point_id] = {
            **payload, "embedding_strategy": STRATEGY, "embedding_model": config.EMBED_MODEL,
            "embedding_context_max_bytes": config.EMBED_CONTEXT_MAX_BYTES,
            "embedding_text": representation.embedding_text, "embedding_context_sources": representation.sources,
            "embedding_context_limitations": list(representation.limitations),
        }
    if expected.keys() != production.keys():
        raise ValueError("Los IDs de producción no corresponden biunívocamente con SQLite.")

    collections = {item.name for item in client.get_collections().collections}
    if target not in collections:
        if verify_only:
            raise ValueError(f"Falta la colección {target}.")
        client.create_collection(target, vectors_config=vectors)
    vector_config(client, target)

    def verify_points(points: dict[str, models.Record]) -> None:
        for point_id, point in points.items():
            if point_id not in expected or point.payload != expected[point_id]:
                raise ValueError(f"Punto experimental incompatible: {point_id}. Usa otro destino para otro snapshot.")
            if (not isinstance(point.vector, list) or len(point.vector) != DIMENSION
                    or not all(isfinite(value) for value in point.vector)):
                raise ValueError(f"Vector experimental inválido: {point_id}.")

    existing = collection_points(client, target, vectors=True)
    verify_points(existing)
    missing = [point_id for point_id in expected if point_id not in existing]
    if missing and verify_only:
        raise ValueError(f"Faltan {len(missing)} puntos en {target}.")
    if not verify_only:
        for key in FILTER_FIELDS:
            client.create_payload_index(target, key, models.PayloadSchemaType.KEYWORD, wait=True)
    print(f"{target}: {len(existing)} verificados, {len(missing)} pendientes.", flush=True)
    measured_tokens: list[int] = []
    for i in range(0, len(missing), batch_size):
        ids = missing[i:i + batch_size]
        values, tokens = embeddings(config, [expected[pid]["embedding_text"] for pid in ids])
        if tokens is not None:
            measured_tokens.append(tokens)
        client.upsert(target, [
            models.PointStruct(id=pid, vector=vec, payload=expected[pid])
            for pid, vec in zip(ids, values, strict=True)
        ], wait=True)
        print(f"{target}: {len(existing) + i + len(ids)}/{len(expected)}", flush=True)

    final = collection_points(client, target, vectors=True)
    verify_points(final)
    if final.keys() != expected.keys():
        raise ValueError("La verificación final de IDs no concuerda.")
    for vid in sorted({row["version_id"] for row in rows}):
        condition = models.Filter(must=[models.FieldCondition(key="version_id", match=models.MatchValue(value=vid))])
        if client.count(target, count_filter=condition, exact=True).count != sum(row["version_id"] == vid for row in rows):
            raise ValueError(f"El filtro de versión no concuerda para {vid}.")
    info = client.get_collection(target)
    if any(key not in info.payload_schema or info.payload_schema[key].data_type != models.PayloadSchemaType.KEYWORD
           for key in FILTER_FIELDS):
        raise ValueError("Faltan índices keyword de filtrado en la colección experimental.")
    if snapshot(config.SQLITE_PATH) != rows:
        raise ValueError("SQLite cambió durante la lectura. Vuelve a validar contra el corpus actual.")
    print(f"{target}: {len(final)} puntos íntegros, {perf_counter() - start:.2f} s.", flush=True)
    if measured_tokens:
        print(f"Ollama prompt_eval_count en {len(measured_tokens)} lotes informados: {sum(measured_tokens)}.", flush=True)
    return len(final)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", default=settings.QDRANT_EXPERIMENT_COLLECTION)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    config = Settings(**{**settings.model_dump(), "QDRANT_EXPERIMENT_COLLECTION": args.collection})
    try:
        digest = hashlib.sha256(args.collection.encode()).hexdigest()
        lock_path = Path(tempfile.gettempdir()) / f"normativa-contextual-{digest}.lock"
        with lock_path.open("a") as lock, closing(QdrantClient(url=config.QDRANT_URL)) as client:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError(f"Ya hay otro indexador o validador de {args.collection} en ejecución.") from exc
            build(config, client, verify_only=args.verify_only)
    except Exception as exc:
        print(f"Indexación experimental fallida: {exc}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
