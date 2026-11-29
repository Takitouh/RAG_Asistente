"""Compara A, H1 y H2 con la misma evidencia y la rúbrica anterior."""
from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from qdrant_client import QdrantClient

from normativa.config import Settings, settings
from normativa.generation.providers import ollama_supports_thinking
from normativa.retrieval.embedding_context import snapshot
from scripts.diagnosticar_rag import save_report
from run_etapa3_capacidad import MANUAL, execute
from run_etapa3_contextual import ALL_CASES, _CONTEXT_RULES, _EXTRAS, add_sources, index
from test_etapa3_calidad import _corpus

PROFILES = {
    "A": ("qwen2.5:7b", "default", "legacy"),
    "H1": ("qwen2.5:7b", "default", "natural_cited"),
    "H2": ("qwen3:8b", "off", "natural_cited"),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--fase", choices=("manual", "rag"), required=True)
    parser.add_argument("--perfil", choices=PROFILES, action="append")
    parser.add_argument("--caso", choices=dict(ALL_CASES), action="append")
    args = parser.parse_args()
    if args.salida.exists() or args.salida.resolve() == Path(settings.SQLITE_PATH).resolve():
        parser.error("La salida debe ser un archivo nuevo y distinto del corpus.")
    questions = dict(ALL_CASES)
    cases = args.caso or (list(questions) if args.fase == "rag" else list(MANUAL))
    if args.fase == "manual" and set(cases) - MANUAL.keys():
        parser.error("Hace falta evidencia manual prefijada para todos los casos.")
    rows = []
    previous_messages = {}
    with TemporaryDirectory(prefix="normativa-natural-citada-") as temporary, closing(QdrantClient(":memory:")) as store:
        path = Path(temporary) / "sintetico.db"
        _corpus(path, store, lambda _: [1., 0.], extra_rules=[*_EXTRAS, *_CONTEXT_RULES])
        add_sources(path)
        sources = snapshot(path)
        assert len(sources) == 39 and path.resolve() != Path(settings.SQLITE_PATH).resolve()
        for profile in args.perfil or PROFILES:
            model, thinking, contract = PROFILES[profile]
            config = Settings(**{**settings.model_dump(), "SQLITE_PATH": str(path), "LLM_PROVIDER": "ollama",
                                 "LLM_MODEL": model, "LLM_THINKING": thinking, "EMBED_MODEL": "bge-m3",
                                 "RAG_GENERATION_CONTRACT": contract, "RAG_VERIFICATION_ENABLED": False,
                                 "RAG_EMBEDDING_STRATEGY": "original", "QDRANT_COLLECTION": "sintetico_original",
                                 "RAG_CONTEXT_TOKENS": 10240, "RAG_OUTPUT_TOKENS": 1400})
            if args.fase == "rag" and not store.collection_exists(config.QDRANT_COLLECTION):
                index(store, config, sources, "original")
            support = ollama_supports_thinking(config.OLLAMA_BASE_URL, model)
            for case in cases:
                row = execute(config, args.fase, profile, case, questions[case], store, support)
                request = row["generation"].get("request")
                if request:
                    message = request["messages"][1]["content"]
                    row["same_evidence_as_first_profile"] = previous_messages.setdefault(case, message) == message
                rows.append(row)
                save_report(args.salida, rows)
                print(profile, case, row["status"], row["assessment"]["passes"],
                      round(row["timings_ms"]["total_ms"]), flush=True)


if __name__ == "__main__":
    main()
