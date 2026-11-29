"""Auditoría de solo lectura de contextual-v1 y de sus rankings guardados."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import httpx
from qdrant_client import QdrantClient

from normativa.config import settings
from normativa.retrieval.embedding_context import _format_body, contextualize, snapshot
from scripts.diagnosticar_rag import save_report
from scripts.indexar_contextual import collection_points


def norm(value: str) -> list[str]:
    return re.findall(r'\w+', value.casefold())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matriz", type=Path, default=Path("data/diagnosticos/etapa3_matriz_ad.json"))
    parser.add_argument("--salida", type=Path)
    args = parser.parse_args()
    if args.salida and args.salida.resolve() in {args.matriz.resolve(), Path(settings.SQLITE_PATH).resolve()}:
        parser.error("Usa una salida distinta de la matriz anterior y SQLite.")

    rows = snapshot(settings.SQLITE_PATH)
    reps = contextualize(rows, settings.EMBED_CONTEXT_MAX_BYTES)
    sample_ids = (
        'uts_tg_2021_art_19_inc_e', 'uts_tg_2021_art_8_inc_e', 'uts_tg_2021_art_19_cuerpo',
        next(r['id'] for r in rows if r['version_id']=='uts_tg_2021' and r['paragrafo_numero']
             and r['articulo_tipo']=='reglamento' and 'Artículo superior' in reps[r['id']].sources),
        next(r['id'] for r in rows if r['articulo_tipo']=='seccion_procedimiento'),
        'ver_p_dc_28_v3_subnum_7_1_act_8', 'ver_f_dc_128_v2_p10_s1',
    )
    stats = defaultdict(Counter)
    added_metadata = Counter()
    for row in rows:
        r = reps[row['id']]
        base = _format_body(r.text) if 'limpieza' in r.sources else r.text
        suffix = r.embedding_text[len(base):]
        group = stats[row['family_profile']]
        group['count'] += 1
        group['original_bytes'] += len(r.text.encode())
        group['contextual_bytes'] += len(r.embedding_text.encode())
        group['larger_than_double'] += len(r.embedding_text.encode()) > 2*len(r.text.encode())
        group.update(r.limitations)
        for line in suffix.splitlines():
            label, _, value = line.partition(': ')
            if label in ('Documento','Tipo de fuente','Versión','Capítulo','Código'):
                added_metadata[(label, value)] += 1

    samples = []
    for cid in sample_ids:
        row = next(r for r in rows if r['id']==cid)
        rep = reps[cid]
        first = set(norm(rep.text.splitlines()[0]))
        heading = set(norm(row['location_hint']))
        samples.append(dict(id=cid, kind=row['articulo_tipo'], location=row['location_hint'],
                            original=rep.text, original_embedding_input=rep.text, contextual=rep.embedding_text,
                            sources=rep.sources, limitations=rep.limitations,
                            original_bytes=len(rep.text.encode()), contextual_bytes=len(rep.embedding_text.encode()),
                            added_bytes=len(rep.embedding_text.encode()) - len(
                                (_format_body(rep.text) if 'limpieza' in rep.sources else rep.text).encode()),
                            net_growth_ratio=round((len(rep.embedding_text.encode())-len(rep.text.encode()))/len(rep.text.encode()),4),
                            header_location_word_overlap=round(len(first&heading)/max(1,len(heading)),4)))

    legacy = json.loads(args.matriz.read_text(encoding="utf-8"))
    old, new = (legacy['retrieval'][key] for key in ('sintetico_original','sintetico_contextual'))
    rankings = {}
    for case in legacy['expected']:
        relevant = set(legacy['expected'][case])
        rankings[case] = {}
        for channel in ('semantic','lexical','hybrid','expanded'):
            first, second = old[case][channel], new[case][channel]
            oldids, newids = first['ids'], second['ids']
            rankings[case][channel] = dict(original=oldids, contextual=newids, changed=oldids!=newids,
                relevant_added=sorted(relevant & (set(newids)-set(oldids))),
                relevant_displaced=sorted(relevant & (set(oldids)-set(newids))),
                coverage_before=first['coverage'], coverage_after=second['coverage'],
                redundancy_before=first['redundant_exact'], redundancy_after=second['redundant_exact'])

    with closing(QdrantClient(url=settings.QDRANT_URL)) as client:
        fingerprints = {}
        contextual_actual = {}
        for name in (settings.QDRANT_COLLECTION,settings.QDRANT_EXPERIMENT_COLLECTION):
            points = collection_points(client,name,vectors=True)
            digest = hashlib.sha256()
            for pid,p in sorted(points.items()):
                digest.update(json.dumps([pid,p.payload,p.vector],sort_keys=True,ensure_ascii=False,
                                         separators=(',',':')).encode())
                if name==settings.QDRANT_EXPERIMENT_COLLECTION:
                    contextual_actual[p.payload['chunk_id']] = p.payload['embedding_text']
            fingerprints[name] = dict(points=len(points),sha256=digest.hexdigest())
    embedding_consistency = sum(contextual_actual[cid] == rep.embedding_text for cid,rep in reps.items())
    r = httpx.post(f'{settings.OLLAMA_BASE_URL}/api/show',json={'model':settings.EMBED_MODEL})
    r.raise_for_status()
    data = dict(samples=samples, stats=stats, rankings=rankings,
                repeated_additions=added_metadata.most_common(12), collection_fingerprints=fingerprints,
                contextual_reconstruction_exact=embedding_consistency,
                bge_limits={k:v for k,v in r.json()['model_info'].items() if k.endswith(('context_length','embedding_length'))})
    if args.salida:
        save_report(args.salida, data)
    print(json.dumps({key:data[key] for key in ('collection_fingerprints','contextual_reconstruction_exact','bge_limits','stats','repeated_additions')},ensure_ascii=False))
    for s in samples: print(s['id'], s['original_bytes'],s['contextual_bytes'],s['net_growth_ratio'],s['sources'],s['limitations'])
    for case, channels in rankings.items():
        print(case,{k:(x['relevant_added'],x['relevant_displaced'],x['coverage_before'],x['coverage_after']) for k,x in channels.items() if x['changed']})


if __name__ == "__main__":
    main()
