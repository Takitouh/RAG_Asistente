import json
from contextlib import closing
from pathlib import Path

from normativa.config import Settings
from normativa.corpus import db
from normativa.generation.generator import NormativeGenerator
from normativa.retrieval.context_expander import expand_normative_context, structural_unit
from normativa.retrieval.models import RetrievedChunk
from test_etapa3_rag import synthetic  # noqa: F401


def register(
    path: Path, cid: str, kind: str, number: int, page: int, end: int, location: str,
    version: str = "plantilla", *, paragraph: str | None = None, literal: str | None = None,
) -> RetrievedChunk:
    with closing(db.get_connection(path)) as conn, conn:
        conn.execute("""
            INSERT INTO chunks (id, version_id, document_id, document_name, articulo_numero, articulo_tipo,
                page_start, page_end, texto, location_hint, paragrafo_numero, inciso_marker, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?, '2026')
        """, (cid, version, version, version, number, kind, page, end, f"Texto para {cid}.",
              location, paragraph, literal))
        row = conn.execute("SELECT * FROM chunks WHERE id=?", (cid,)).fetchone()
        return RetrievedChunk(cid, version, 0.2, dict(row), row["texto"], location)


def test_format_repeated_ordinals_are_scoped_to_page_range(synthetic):
    path, retriever = synthetic
    first = register(path, "primera", "formato_seccion", 1, 4, 4, "Sección homónima")
    second = register(path, "segunda", "formato_seccion", 1, 5, 5, "Sección homónima")
    span = register(path, "otra", "formato_seccion", 1, 6, 7, "Sección que continúa")
    assert expand_normative_context([first], path, "plantilla") == [first]
    assert expand_normative_context([span], path, "plantilla") == [span]
    assert len({structural_unit(chunk) for chunk in (first, second, span)}) == 3

    generator = NormativeGenerator(config=Settings(RAG_MAX_CONTEXT_CHUNKS=1))
    selection = generator.select_context("Pregunta sintética", [first, second])
    assert structural_unit(second) in selection.incomplete_units
    assert structural_unit(first) not in selection.incomplete_units
    prompt = json.loads(generator._prompt("Pregunta sintética", selection.chunks, selection.incomplete_units))
    assert [item["unidad_incompleta"] for item in prompt["evidencia"]] == [0]

    continuation = register(path, "continuacion", "formato_seccion", 1, 5, 5, "Sección homónima, parte 2")
    ordered = retriever._context_order([first, second])
    assert [chunk.chunk_id for chunk in ordered] == ["primera", "segunda", continuation.chunk_id]
    assert structural_unit(ordered[-1]) == structural_unit(second)


def test_multpage_procedure_and_homonymous_activities(synthetic):
    path, _ = synthetic
    activity = register(path, "a", "actividad_procedimiento", 1, 1, 2, "P-X, 7.1 Actividad 1")
    register(path, "b", "actividad_procedimiento", 2, 3, 3, "P-X, 7.1 Actividad 2")
    register(path, "no", "actividad_procedimiento", 2, 4, 5, "P-X, 7.2 Actividad 2")
    numeral = register(path, "numeral-a", "seccion_procedimiento", 3, 1, 2, "Numeral 3, parte 1")
    register(path, "numeral-b", "seccion_procedimiento", 3, 3, 4, "Numeral 3, parte 2")
    assert [chunk.chunk_id for chunk in expand_normative_context([activity], path, "plantilla")] == ["a", "b"]
    parts = expand_normative_context([numeral], path, "plantilla")
    assert [(chunk.chunk_id, chunk.payload["page_end"]) for chunk in parts] == [("numeral-a", 2), ("numeral-b", 4)]


def test_multpage_article_stays_within_version(synthetic):
    path, _ = synthetic
    root = register(path, "cuerpo", "reglamento", 71, 1, 2, "Artículo 71", "antigua")
    register(path, "excepcion", "reglamento", 71, 3, 3, "Artículo 71 / Parágrafo 1", "antigua", paragraph="1")
    register(path, "literal-a", "reglamento", 71, 3, 3, "Artículo 71 / Literal a", "antigua", literal="a")
    register(path, "otro", "reglamento", 71, 1, 3, "Artículo 71", "nueva")
    result = expand_normative_context([root], path, "antigua")
    assert [chunk.chunk_id for chunk in result] == ["cuerpo", "literal-a", "excepcion"]
    assert all(chunk.version_id == "antigua" for chunk in result)
