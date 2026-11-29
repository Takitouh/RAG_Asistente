"""Repite contextos archivados variando únicamente etiquetas erróneas."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from time import perf_counter

from normativa.config import settings
from normativa.corpus.source_type import source_type
from normativa.generation.generator import NormativeGenerator
from normativa.generation.providers import GenerationError
from normativa.retrieval.models import RetrievedChunk
from scripts.diagnosticar_rag import diagnostic_secrets, sanitize, save_report
from scripts.evaluar_banco import local_endpoint


class Replay(NormativeGenerator):
    def __init__(self, frozen):
        super().__init__(capture_request=True)
        self.frozen = frozen

    def _prompt(self, query, chunks, incomplete_units):
        return self.frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fuente", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    if not local_endpoint(settings.OLLAMA_BASE_URL, "ollama") or settings.LLM_PROVIDER != "ollama":
        parser.error("Se requiere Ollama local.")
    source = json.loads(args.fuente.read_text())
    uri = Path(settings.SQLITE_PATH).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        chunks = {r["id"]: dict(r) for r in db.execute("SELECT * FROM chunks")}
    records = json.loads(args.salida.read_text()) if args.salida.exists() else []
    done = {(r["case"],r["repeat"],r["variant"]) for r in records}
    for row in source["runs"]:
        repeat = row["repeat"]
        if repeat > 2:
            continue
        req = row["diagnostics"]["generation"]["request"]
        payload = json.loads(req["messages"][1]["content"])
        pairs = []
        for old,capture in zip(payload["evidencia"],row["context"],strict=True):
            original = chunks[capture["chunk_id"]]
            assert original["texto"] == old["texto"] and original["version_id"] == capture["version_id"]
            assert old["id"] == capture["reference"]
            pairs.append((old,RetrievedChunk(capture["chunk_id"],original["version_id"],0,original,
                                            original["texto"],original["location_hint"])))
        corrected = NormativeGenerator._prompt(payload["consulta"], [c for _,c in pairs], set())
        entries = json.loads(corrected)["evidencia"]
        assert all({k:v for k,v in fresh.items() if k not in {"tipo_fuente","unidad_incompleta"}} ==
                   {k:v for k,v in old.items() if k not in {"tipo_fuente","unidad_incompleta"}}
                   for fresh,(old,_) in zip(entries,pairs,strict=True))
        affected = [i for i,(old,chunk) in enumerate(pairs)
                    if old["tipo_fuente"] == "reglamento_estructurado" and
                    source_type(chunk.payload["articulo_tipo"]) in {"procedimiento","formato","documento_general"}]
        for variant in (("A","M") if repeat == 1 else ("M","A")):
            if (row["case"],repeat,variant) in done:
                continue
            labels = [e["tipo_fuente"] for e in entries]
            if variant == "A":
                for i in affected:
                    labels[i] = pairs[i][0]["tipo_fuente"]
            evidence = [{**old,"tipo_fuente":label} for (old,_),label in zip(pairs,labels,strict=True)]
            frozen = json.dumps({**payload,"evidencia":evidence},ensure_ascii=False,separators=(",",":"))
            generator = Replay(frozen)
            assert generator.system_prompt == req["messages"][0]["content"]
            assert generator._schema == req["format"]
            metrics, timings = {}, {}
            start = perf_counter()
            try:
                outcome = generator.generate(payload["consulta"],[c for _,c in pairs],timings,metrics)
                result = outcome.model_dump(mode="json")
                error = None
            except GenerationError as exc:
                result = None
                error = {"code":exc.code,"message":str(exc)}
            if metrics.get("request"):
                assert all(metrics["request"][key] == req[key] for key in ("model","options","stream","truncate"))
            records.append(sanitize({"case":row["case"],"repeat":repeat,"variant":variant,
                                     "affected_aliases":[pairs[i][0]["id"] for i in affected],
                                     "alias_to_chunk":{old["id"]:c.chunk_id for old,c in pairs},
                                     "generation":metrics,"outcome":result,"error":error,
                                     "total_ms":(perf_counter()-start)*1000},diagnostic_secrets(settings)))
            save_report(args.salida, records)
            print(row["case"],repeat,variant,len(affected),error or result["status"],flush=True)


if __name__ == "__main__":
    main()
