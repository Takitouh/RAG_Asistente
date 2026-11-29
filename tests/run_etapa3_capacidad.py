"""Evaluación diagnóstica local de capacidad generativa sobre un corpus ficticio."""
from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from qdrant_client import QdrantClient

from normativa.config import Settings, settings
from normativa.generation.providers import ollama_supports_thinking
from normativa.retrieval.embedding_context import snapshot
from scripts.diagnosticar_rag import automatic_retriever, diagnose, diagnose_natural, save_report
from run_etapa3_contextual import ALL_CASES, _CONTEXT_RULES, _EXTRAS, add_sources, assess, index
from test_etapa3_calidad import _corpus

PROFILES = {
    "G1": ("qwen2.5:7b", "default"), "G2": ("qwen3:8b", "off"),
    "G3": ("qwen3:8b", "on"), "G4": ("qwen3:8b", "default"),
}
MANUAL = {
    "condiciones": ["regla", "excepcion", "recomendacion"], "premisa": ["excepcion", "recomendacion"],
    "limites": ["limite-base", "limite-excepcion"], "complemento": ["cierre", "acuse"],
    "enumeracion": ["lista", "lista-a", "lista-b", "lista-c", "lista-d", "lista-e", "lista-f", "lista-g"],
    "parcial": ["excepcion", "regla"], "abstencion": ["limite-base", "limite-excepcion", "confusor"],
    "fuera_alcance": ["regla", "excepcion", "recomendacion"],
}
NATURAL_CASES = ("premisa", "limites", "abstencion", "enumeracion")


def residency(config: Settings) -> dict | None:
    try:
        r = httpx.get(f"{config.OLLAMA_BASE_URL.rstrip('/')}/api/ps", timeout=3)
        r.raise_for_status()
        return {
            "loaded": [{key: model[key] for key in ("name", "size", "size_vram", "context_length") if key in model}
                       for model in r.json()["models"]],
        }
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def execute(config, phase, profile, case, question, store, support):
    before = residency(config)
    if phase == "natural":
        result = diagnose_natural(config, question, MANUAL[case])
    elif phase == "rag":
        result = diagnose(config, question, retriever=automatic_retriever(config, client=store))
    else:
        result = diagnose(config, question, chunk_ids=MANUAL[case])
        assert not result["manual_missing"], (case, result["manual_missing"])
    if phase != "natural":
        result["assessment"] = assess(case, result)
    result["generation"].setdefault("thinking_configuration", {}).update(supported=support)
    return {"phase": phase, "profile": profile, "case": case, "residency_before": before,
            "residency_after": residency(config), **result}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--fase", choices=("manual", "natural", "rag"), required=True)
    parser.add_argument("--perfil", choices=PROFILES, action="append")
    parser.add_argument("--caso", choices=dict(ALL_CASES), action="append")
    parser.add_argument("--salida-tokens", type=int, default=1400)
    args = parser.parse_args()
    if args.salida.resolve() == Path(settings.SQLITE_PATH).resolve() or args.salida.exists():
        parser.error("La salida debe ser un archivo nuevo y distinto del corpus.")
    if args.fase != "rag" and set(args.caso or ()) - MANUAL.keys():
        parser.error("Los casos de una prueba manual deben tener evidencia prefijada.")
    questions = dict(ALL_CASES)
    rows = []
    with TemporaryDirectory(prefix="normativa-capacidad-") as temporary, closing(QdrantClient(":memory:")) as store:
        path = Path(temporary) / "sintetico.db"
        _corpus(path, store, lambda _: [1., 0.], extra_rules=[*_EXTRAS, *_CONTEXT_RULES])
        add_sources(path)
        initial_count = len(snapshot(path))
        assert initial_count == 39 and path.resolve() != Path(settings.SQLITE_PATH).resolve()
        for profile in args.perfil or tuple(PROFILES):
            model, thinking = PROFILES[profile]
            config = Settings(**{**settings.model_dump(), "SQLITE_PATH": str(path), "LLM_PROVIDER": "ollama",
                                 "LLM_MODEL": model, "LLM_THINKING": thinking, "EMBED_MODEL": "bge-m3",
                                 "RAG_GENERATION_CONTRACT": "legacy", "RAG_VERIFICATION_ENABLED": False,
                                 "RAG_EMBEDDING_STRATEGY": "original", "QDRANT_COLLECTION": "sintetico_original",
                                 "RAG_CONTEXT_TOKENS": 10240, "RAG_OUTPUT_TOKENS": args.salida_tokens})
            if args.fase == "rag" and not store.collection_exists(config.QDRANT_COLLECTION):
                index(store, config, snapshot(path), "original")
            cases = args.caso or (tuple(questions) if args.fase == "rag" else NATURAL_CASES if args.fase == "natural"
                                  else ("premisa", "limites") if profile == "G4" else tuple(MANUAL))
            supports = ollama_supports_thinking(config.OLLAMA_BASE_URL, model)
            for case in cases:
                row = execute(config, args.fase, profile, case, questions[case], store, supports)
                rows.append(row)
                save_report(args.salida, rows)
                print(profile, args.fase, case, row["status"], row.get("assessment", {}).get("passes"),
                      round(row["timings_ms"]["total_ms"]), flush=True)


if __name__ == "__main__":
    main()
