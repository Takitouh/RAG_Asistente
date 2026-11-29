"""Representación vectorial reproducible a partir del snapshot documental."""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

STRATEGY = "contextual-v1"
_FURNITURE = re.compile(
    r"(?:DOCENCIA(?:\s+P[ÁA]GINA\s+\d+)?|P[ÁA]GINA\s+\d+(?:\s+DE\s+\d+)?|DE\s+\d+)", re.I,
)
_REGULATORY_HEADING = re.compile(r"(?:Capítulo [^\n]+\.\s+)?Artículo [^\n]+:", re.I)


@dataclass(frozen=True)
class EmbeddingRepresentation:
    text: str
    embedding_text: str
    sources: dict[str, str]
    limitations: tuple[str, ...]


def snapshot(db_path: str | Path, version_ids: list[str] | None = None) -> list[dict]:
    """Carga datos del índice sin escribir sobre el corpus.

    La construcción de la colección abarca todas las versiones. El diagnóstico
    de consultas entrega explícitamente el snapshot de versiones autorizadas.
    """
    if version_ids == []:
        return []
    where = ""
    if version_ids is not None:
        where = f"WHERE c.version_id IN ({','.join('?' for _ in version_ids)})"
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            f"""
            SELECT c.*, v.nombre AS version_name, v.numero_version_institucional,
                   v.numero_acuerdo, v.anio, f.codigo AS document_code,
                   f.perfil_procesamiento AS family_profile
            FROM chunks c
            JOIN versions v ON v.id = c.version_id AND v.document_id = c.document_id
            LEFT JOIN families f ON f.id = v.family_id
            {where}
            ORDER BY c.version_id, c.id
            """,
            version_ids or [],
        )]


def _normalized(text: str) -> str:
    return " ".join(text.casefold().split())


def _document_unit(row: dict) -> tuple:
    return (row["version_id"], row["document_id"], row["articulo_tipo"], row["capitulo_numero"],
            row["articulo_numero"], row["articulo_ordinal"])


def _regulatory_body(text: str) -> str:
    first, sep, body = text.partition("\n")
    return body.strip() if sep and _REGULATORY_HEADING.fullmatch(first) else text.strip()


def _format_body(text: str) -> str:
    lines = text.splitlines()
    cleaned = "\n".join(
        line for i, line in enumerate(lines)
        if not ((i < 8 or i >= len(lines) - 4) and _FURNITURE.fullmatch(line.strip()))
    ).strip()
    return cleaned or text


def contextualize(rows: list[dict], max_added_bytes: int) -> dict[str, EmbeddingRepresentation]:
    """Añade contexto verificable y conserva las condiciones superiores completas."""
    parents: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        if row["articulo_tipo"] in {"reglamento", "acuerdo"} and row["articulo_numero"] is not None:
            if row["inciso_marker"] is None:
                parents[(*_document_unit(row), row["paragrafo_numero"])].append(row)

    results = {}
    for row in rows:
        original = row["texto"]
        kind = row["articulo_tipo"]
        is_format = kind.startswith("formato_")
        base = _format_body(original) if is_format else original
        sources: dict[str, str] = {}
        limitations: list[str] = []
        additions: list[str] = []
        remaining = max_added_bytes

        def add(label: str, content: str | None, source: str) -> None:
            nonlocal remaining
            if not content or _normalized(content) in _normalized("\n".join([base, *additions])):
                return
            entry = f"{label}: {content}"
            size = len(("\n\n" + entry).encode("utf-8"))
            if size > remaining:
                limitations.append(f"presupuesto:{label}")
                return
            additions.append(entry)
            sources[label] = source
            remaining -= size

        paragraph = row["paragrafo_numero"]
        literal = row["inciso_marker"]
        if kind in {"reglamento", "acuerdo"} and (literal is not None or paragraph is not None):
            if row["articulo_numero"] is None:
                limitations.append("unidad_superior_sin_numero")
            else:
                parent_levels = [(None, "Artículo superior")]
                if literal is not None and paragraph is not None:
                    parent_levels.insert(0, (paragraph, "Parágrafo superior"))
                for level, label in parent_levels:
                    matches = parents.get((*_document_unit(row), level), [])
                    if len(matches) == 1:
                        parent = matches[0]
                        add(label, _regulatory_body(parent["texto"]), parent["id"])
                    else:
                        limitations.append(f"{label}: {'ambiguo' if matches else 'ausente'}")

        add("Documento", row["version_name"] or row["document_name"], "versiones.nombre")
        version = row["numero_version_institucional"] or row["numero_acuerdo"] or str(row["anio"] or "")
        add("Versión", version, "metadatos de versión")
        add("Código", row["document_code"], "familias.codigo")
        add("Tipo de fuente", (row["family_profile"] or kind).replace("_", " "), "perfil o tipo de unidad")
        add("Capítulo", row["capitulo_titulo"], "chunks.capitulo_titulo")

        location = row["location_hint"]
        if not is_format:
            location = re.sub(r"\s+\(págs?\. [^)]+\)$", "", location, flags=re.I)
        # El parser cambia solo la puntuación de algunos rótulos que incorpora al texto.
        location_words = " ".join(re.findall(r"\w+", location.casefold()))
        header_words = " ".join(re.findall(r"\w+", base.split("\n", 1)[0].casefold()))
        if location_words and location_words not in header_words:
            add("Ubicación", location, "chunks.location_hint")

        if base != original and is_format:
            sources["limpieza"] = "rótulos de paginación o área al inicio o final"
        results[row["id"]] = EmbeddingRepresentation(
            original, "\n\n".join([base, *additions]), sources, tuple(limitations),
        )
    return results
