"""Matriz A–D reproducible con BGE-M3 y Qwen2.5:7b sobre un corpus ficticio."""
from __future__ import annotations

import argparse
import statistics
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from qdrant_client import QdrantClient, models

from normativa.config import Settings, settings
from normativa.corpus import db
from normativa.generation.rag_service import authorized_versions
from normativa.retrieval.embedding_context import STRATEGY, contextualize, snapshot
from normativa.retrieval.indexer import QdrantCorpusIndexer
from scripts.diagnosticar_rag import automatic_retriever, diagnose, save_report
from scripts.indexar_contextual import DIMENSION, embeddings
from test_etapa3_calidad import _corpus
from run_etapa3_experiment import CASES, REQUIRED, _EXTRAS, score

_CONTEXT_RULES = [
    ("estuario", 142, None, None, "Artículo 142", "Para traslados de brújulas en el estuario con oleaje alto se exigen los elementos indicados en los literales siguientes."),
    ("estuario-a", 142, None, "a", "Artículo 142 / Literal a", "Un estuche estanco."),
    ("planicie", 143, None, None, "Artículo 143", "Para traslados de brújulas en la planicie con viento alto se exigen los elementos indicados en los literales siguientes."),
    ("planicie-a", 143, None, "a", "Artículo 143 / Literal a", "Una funda de lona."),
]
_CONTEXT_CASES = [
    ("literal_dependiente", "¿Qué estuche se exige para trasladar brújulas en el estuario si el oleaje es alto?"),
    ("actividad_homonima", "¿De qué color es el acuse para confirmar la recepción de muestras?"),
    ("formato_repetitivo", "¿Qué campo registra la presión de la esclusa y en qué unidad se escribe?"),
    ("version_inactiva", "¿Cuántas jornadas dura la custodia del prisma para el grupo Ámbar?"),
    ("fuera_alcance", "¿Cuál es la masa media de Saturno?"),
]
_CONTEXT_EXPECTED = {
    "literal_dependiente": ({"estuario", "estuario-a"}, {"estuche", "estanco"}, {"lona"}, "complete"),
    "actividad_homonima": ({"confusor"}, {"naranja"}, {"azul"}, "complete"),
    "formato_repetitivo": ({"formulario-a"}, {"presión", "kilopascales"}, {"temperatura", "inspector"}, "complete"),
    "version_inactiva": ({"regla"}, {"17"}, {"81"}, "complete"),
    "fuera_alcance": (set(), set(), set(), "out_of_scope"),
}
RELEVANT = {**REQUIRED, **{key: values[0] for key, values in _CONTEXT_EXPECTED.items()}}
ALL_CASES = [*CASES, *_CONTEXT_CASES]


def add_sources(path: Path) -> None:
    with closing(db.get_connection(path)) as conn, conn:
        for version, family, profile, active, records in (
            ("reglas-anterior", "fam_reglamento_tg", "reglamento_estructurado", 0,
             [("regla-anterior", "reglamento", "Artículo 73",
               "La custodia del prisma dura 81 jornadas para el grupo Ámbar.")]),
            ("formulario", "fam_f_dc_124", "formato_institucional", 1, [
                ("formulario-a", "formato_seccion", "Placa QX-17 / Mediciones / Presión",
                 "DOCENCIA\nPÁGINA 1\nDE 3\nPlaca de la esclusa QX-17\nPresión medida (kilopascales)."),
                ("formulario-b", "formato_seccion", "Placa QX-17 / Mediciones / Temperatura",
                 "DOCENCIA\nPÁGINA 2\nDE 3\nPlaca de la esclusa QX-17\nTemperatura medida (grados)."),
                ("formulario-c", "formato_seccion", "Placa QX-17 / Firmas",
                 "DOCENCIA\nPÁGINA 3\nDE 3\nPlaca de la esclusa QX-17\nFirma del inspector."),
            ]),
        ):
            conn.execute("INSERT INTO documents VALUES (?,?,?,?,70,'2026-01-01')",
                         (version, version + ".pdf", "/tmp/" + version, version))
            conn.execute(
                """INSERT INTO versions (id, document_id, family_id, nombre, perfil_procesamiento, is_active,
                    estado_revision, status, created_at, updated_at, chunks_count)
                    VALUES (?,?,?,?,?,?,'APROBADO','PROCESADO','2026-01-01','2026-01-01',?)""",
                (version, version, family, version, profile, active, len(records)),
            )
            for i, (cid, kind, location, body) in enumerate(records, 1):
                conn.execute(
                    """INSERT INTO chunks (id, version_id, document_id, document_name, articulo_numero,
                        articulo_tipo, page_start, page_end, texto, location_hint, created_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,'2026-01-01')""",
                    (cid, version, version, version, 73 if not active else None, kind, i, i, body, location),
                )


def index(store: QdrantClient, config: Settings, rows: list[dict], strategy: str) -> dict:
    name = config.QDRANT_COLLECTION
    start = perf_counter()
    representations = contextualize(rows, config.EMBED_CONTEXT_MAX_BYTES) if strategy == STRATEGY else {}
    store.create_collection(name, vectors_config=models.VectorParams(size=DIMENSION, distance=models.Distance.COSINE))
    token_counts = []
    for i in range(0, len(rows), 16):
        batch = rows[i:i + 16]
        inputs = [representations[row["id"]].embedding_text if representations else row["texto"] for row in batch]
        vectors, tokens = embeddings(config, inputs)
        if tokens is not None:
            token_counts.append(tokens)
        store.upsert(name, [
            models.PointStruct(
                id=QdrantCorpusIndexer.generate_point_id(row["version_id"], row["id"]), vector=vector,
                payload={**row, "chunk_id": row["id"], "text": row["texto"], **({
                    "embedding_strategy": STRATEGY, "embedding_text": representations[row["id"]].embedding_text,
                    "embedding_context_sources": representations[row["id"]].sources,
                    "embedding_context_limitations": list(representations[row["id"]].limitations),
                    "embedding_context_max_bytes": config.EMBED_CONTEXT_MAX_BYTES,
                } if representations else {})},
            )
            for row, vector in zip(batch, vectors, strict=True)
        ], wait=True)
    return {"indexed": len(rows), "indexing_ms": (perf_counter() - start) * 1000,
            "embedding_tokens_reported": sum(token_counts) if token_counts else None}


def rank_metrics(chunks, expected: set[str], k: int) -> dict:
    first = chunks[:k]
    ids = [chunk.chunk_id for chunk in first]
    identities = {(chunk.version_id, " ".join(chunk.text.casefold().split())) for chunk in first}
    hits = set(ids) & expected
    return {
        "recall": len(hits) / len(expected) if expected else None, "precision": len(hits) / k,
        "reciprocal_rank": next((1 / i for i, cid in enumerate(ids, 1) if cid in expected), 0) if expected else None,
        "coverage": len(hits), "expected": len(expected),
        "redundant_exact": len(ids) - len(identities), "ids": ids,
    }


def assess(case: str, result: dict) -> dict:
    if case in REQUIRED:
        quality = score(case, result)
    else:
        expected, required, forbidden, target = _CONTEXT_EXPECTED[case]
        answer = result["response"].casefold()
        citations = {item["chunk_id"] for item in result["citations"]}
        content = all(term in answer for term in required) and all(term not in answer for term in forbidden)
        if not expected:
            content = content and not citations
        quality = {
            "status": result["status"] == target, "content": content,
            "citations": expected <= citations, "citation_precision": len(citations & expected) / len(citations) if citations else None,
            "passes": content and result["status"] == target and expected <= citations,
        }
    expected_ids = RELEVANT[case]
    cited = {item["chunk_id"] for item in result["citations"]}
    quality["exact_citations"] = cited == expected_ids
    quality["acceptance"] = result["generation"].get("validation", {}).get("accepted") is True
    return quality


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--perfil", choices=("A", "B", "C", "D"), action="append")
    parser.add_argument("--caso", choices=tuple(RELEVANT), action="append")
    parser.add_argument("--solo-recuperacion", action="store_true")
    args = parser.parse_args()
    if args.salida.resolve() == Path(settings.SQLITE_PATH).resolve():
        parser.error("La salida del informe debe ser distinta de SQLite.")
    cases = [(case, question) for case, question in ALL_CASES if not args.caso or case in args.caso]
    configs = {
        profile: Settings(**{**settings.model_dump(),
                            "LLM_MODEL": "qwen2.5:7b", "EMBED_MODEL": "bge-m3", "LLM_PROVIDER": "ollama",
                            "RAG_GENERATION_CONTRACT": contract, "QDRANT_COLLECTION": name,
                            "RAG_EMBEDDING_STRATEGY": "contextual" if name.endswith("_contextual") else "original"})
        for profile, contract, name in (
            ("A", "legacy", "sintetico_original"), ("B", "compact", "sintetico_original"),
            ("C", "legacy", "sintetico_contextual"), ("D", "compact", "sintetico_contextual"),
        ) if not args.perfil or profile in args.perfil
    }
    report = {"expected": {case: sorted(RELEVANT[case]) for case, _ in cases}, "index": {}, "retrieval": {}, "generation": []}
    with TemporaryDirectory(prefix="normativa-exp-") as tmp, closing(QdrantClient(":memory:")) as store:
        path = Path(tmp) / "corpus.db"
        _corpus(path, store, lambda _: [1.0, 0.0], extra_rules=[*_EXTRAS, *_CONTEXT_RULES])
        add_sources(path)
        dup = db.detect_sha256_duplicates("reglas", path)
        report["duplicate_detection"] = len(dup) == 1
        assert len(dup) == 1
        rows = snapshot(path)
        auth = [version.id for version in authorized_versions(path)]
        assert "reglas-anterior" not in auth
        for config in configs.values():
            config.SQLITE_PATH = str(path)
            name = config.QDRANT_COLLECTION
            if name in report["index"]:
                continue
            strategy = STRATEGY if name.endswith("_contextual") else "original"
            report["index"][name] = index(store, config, rows, strategy)
            retriever = automatic_retriever(config, client=store)
            metrics = {}
            for case, question in cases:
                timings = {}
                retrieval = retriever.retrieve(question, authorized_version_ids=auth, timings=timings)
                assert all(chunk.version_id in auth for chunk in retrieval.chunks)
                expected = RELEVANT[case]
                metrics[case] = {
                    "semantic": rank_metrics(retrieval.rankings["semantic"], expected, config.RAG_TOP_K),
                    "lexical": rank_metrics(retrieval.rankings["lexical"], expected, config.RAG_TOP_K),
                    "hybrid": rank_metrics(retrieval.seeds, expected, config.RAG_TOP_K),
                    "expanded": rank_metrics(retrieval.chunks, expected, len(retrieval.chunks) or 1),
                    "timings_ms": timings,
                }
            report["retrieval"][name] = metrics
        save_report(args.salida, report)
        if not args.solo_recuperacion:
            for case, question in cases:
                for profile, config in configs.items():
                    result = diagnose(config, question, retriever=automatic_retriever(config, client=store),
                                      embedding_strategy=STRATEGY if profile in "CD" else "original")
                    assessment = assess(case, result)
                    report["generation"].append({"case": case, "profile": profile, "assessment": assessment, **result})
                    save_report(args.salida, report)
                    print(profile, case, result["status"], assessment["passes"], flush=True)
    report["summary"] = {
        profile: {
            "cases": len(results),
            "passes": sum(item["assessment"]["passes"] for item in results),
            "accepted": sum(item["assessment"]["acceptance"] for item in results),
            "median_ms": statistics.median(item["timings_ms"]["total_ms"] for item in results),
        }
        for profile in configs
        if (results := [item for item in report["generation"] if item["profile"] == profile])
    }
    save_report(args.salida, report)


if __name__ == "__main__":
    main()
