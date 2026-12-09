"""Expansión por unidad documental dentro de una misma versión."""
from __future__ import annotations

import re
from unicodedata import normalize
from contextlib import closing
from pathlib import Path

from normativa.corpus import db
from normativa.retrieval.models import RetrievedChunk

_ACTIVITY = "actividad_procedimiento"
_SUBSECTION = re.compile(r"(?<![\d.])(\d+(?:\.\d+)*)(?:\s+[^/\n]+?/)?\s+Actividad\s+\d+\b", re.IGNORECASE)


def procedure_subsection(location: str) -> str | None:
    match = _SUBSECTION.search(location)
    return match[1] if match else None


def structural_unit(chunk: RetrievedChunk) -> tuple:
    number = chunk.payload.get("articulo_numero")
    kind = chunk.payload.get("articulo_tipo", "reglamento")
    if kind.startswith("formato_"):
        payload = chunk.payload
        start, end = payload.get("page_start"), payload.get("page_end")
        if number is None or start is None or end is None:
            return (chunk.version_id, chunk.chunk_id)
        # El ordinal se reinicia por página. El rango conserva un fragmento multipágina indiviso.
        return (chunk.version_id, kind, int(number), None, payload.get("document_id"), start, end)
    if number is None:
        return (chunk.version_id, chunk.chunk_id)
    section = procedure_subsection(chunk.location_hint) if kind == _ACTIVITY else None
    return (chunk.version_id, kind, int(number), section, chunk.payload.get("document_id"))


def article_part(chunk: RetrievedChunk) -> str:
    if chunk.payload.get("inciso_marker") is not None:
        return "literal"
    if (chunk.payload.get("paragrafo_numero") is not None or "_par_" in chunk.chunk_id
            or re.search(r"\bpar[aá]grafo\b", chunk.location_hint, re.I)):
        return "paragraph"
    return "body"


def _document_order(chunk: RetrievedChunk) -> tuple:
    payload = chunk.payload
    return (
        payload.get("capitulo_numero") or 0, payload.get("articulo_numero") or 0,
        ("body", "literal", "paragraph").index(article_part(chunk)),
        payload.get("page_start") or 0,
    )


_LIST_CUE = re.compile(r"\b(?:cuales|lista|listado|enumera\w*|(?:menciona|indica)\s+tod[oa]s)\b")


def query_terms(text: str) -> list[str]:
    plain = normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()
    stop = {"cual", "cuales", "son", "todas", "todos", "lista", "listar", "enumerar", "enumera",
            "del", "las", "los", "para", "segun", "una", "articulo", "que", "por", "con", "como", "cada",
            "enumere", "listado", "indique", "indica", "el", "la", "de", "en", "un"}
    return [term for term in re.findall(r"[a-z]+", plain) if len(term) >= 3 and term not in stop]


def requests_enumeration(query: str) -> bool:
    plain = normalize("NFKD", query.casefold()).encode("ascii", "ignore").decode()
    return _LIST_CUE.search(plain) is not None


def find_enumerated_article(
    query: str, db_path: Path | str | None, versions: list[str],
) -> RetrievedChunk | None:
    """Busca un encabezado de lista por coincidencia de frase en el corpus autorizado."""
    plain = normalize("NFKD", query.casefold()).encode("ascii", "ignore").decode()
    cue = _LIST_CUE.search(plain)
    # Solo acota las palabras usadas para identificar la lista. La búsqueda
    # híbrida y la generación reciben siempre la pregunta completa.
    terms = query_terms(re.split(r"[?.;!]", plain[cue.start():], maxsplit=1)[0] if cue else plain)
    phrases = [(size, " ".join(terms[i:i + size])) for size in range(2, min(5, len(terms)) + 1)
               for i in range(len(terms) - size + 1)]
    if not phrases:
        return None
    placeholders = ",".join("?" for _ in versions)
    with closing(db.get_connection(db_path)) as conn:
        rows = conn.execute(f"""
            SELECT c.* FROM chunks c
            WHERE c.version_id IN ({placeholders}) AND c.articulo_tipo = 'reglamento'
              AND c.articulo_numero IS NOT NULL AND c.inciso_marker IS NULL
              AND EXISTS (SELECT 1 FROM chunks i
                          WHERE i.version_id = c.version_id AND i.document_id = c.document_id
                            AND i.articulo_tipo = c.articulo_tipo AND i.articulo_numero = c.articulo_numero
                            AND i.inciso_marker IS NOT NULL)
            ORDER BY c.version_id, c.articulo_numero, c.id
        """, versions)
        best = None
        rank = (0, 0)
        tied = False
        for row in rows:
            chunk = RetrievedChunk(row["id"], row["version_id"], 0.0, {**dict(row), "origin": "structural_heading"},
                                   row["texto"], row["location_hint"])
            if article_part(chunk) != "body":
                continue
            title = " " + " ".join(query_terms(row["capitulo_titulo"] or "")) + " "
            intro = " " + " ".join(query_terms(chunk.text.partition("\n")[2])) + " "
            if f" {terms[0]} " not in title and f" {terms[0]} " not in intro:
                continue
            title_match = max((n for n, phrase in phrases if f" {phrase} " in title), default=0)
            intro_match = max((n for n, phrase in phrases if f" {phrase} " in intro), default=0)
            score = (max(title_match, intro_match), min(title_match, intro_match))
            if score > rank:
                best, rank, tied = chunk, score, False
            elif score == rank and best is not None and structural_unit(chunk) != structural_unit(best):
                tied = True
    return None if tied else best


def expand_normative_context(
    initial_chunks: list[RetrievedChunk],
    db_path: Path | str | None,
    version_id: str,
    query: str = "",
) -> list[RetrievedChunk]:
    """Añade subdivisiones de artículos o actividades vecinas del mismo subnumeral."""
    initial = [chunk for chunk in initial_chunks if chunk.version_id == version_id]
    anchors: dict[tuple, RetrievedChunk] = {}
    for chunk in initial:
        unit = structural_unit(chunk)
        if len(unit) >= 4:
            anchors.setdefault(unit, chunk)
    if not anchors:
        return initial

    expanded = {chunk.chunk_id: chunk for chunk in initial}
    positions: dict[str, int] = {}
    with closing(db.get_connection(db_path)) as conn:
        for unit, seed in anchors.items():
            _, kind, number, subsection = unit[:4]
            if kind == _ACTIVITY and subsection is None:
                continue
            document = seed.payload.get("document_id")
            if document is None:
                document = conn.execute("SELECT document_id FROM chunks WHERE id=? AND version_id=?",
                                        (seed.chunk_id, version_id)).fetchone()
                if document is None:
                    continue
                document = document["document_id"]
            distance = 1 if kind == _ACTIVITY else 0
            rows = conn.execute(
                """
                SELECT * FROM chunks
                WHERE version_id = ? AND articulo_tipo = ?
                  AND articulo_numero BETWEEN ? AND ?
                  AND document_id = ?
                ORDER BY page_start, rowid
                """,
                (version_id, kind, number - distance, number + distance,
                 document),
            )
            for pos, row in enumerate(rows):
                positions.setdefault(row["id"], pos)
                location = row["location_hint"]
                if row["id"] in expanded or (kind == _ACTIVITY and procedure_subsection(location) != subsection):
                    continue
                candidate = RetrievedChunk(
                    chunk_id=row["id"], version_id=version_id, score=seed.score,
                    payload={**dict(row), "origin": "context_expansion"},
                    text=row["texto"], location_hint=location,
                )
                if kind.startswith("formato_") and structural_unit(candidate) != unit:
                    continue
                expanded[row["id"]] = candidate
    if len(expanded) == len(initial):
        return initial
    return sorted(expanded.values(), key=lambda chunk: (*_document_order(chunk), positions.get(chunk.chunk_id, 0)))
