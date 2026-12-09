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


def set_text(path, chunk, text, title=""):
    with closing(db.get_connection(path)) as conn, conn:
        conn.execute("UPDATE chunks SET texto=?, capitulo_titulo=? WHERE id=?", (text, title, chunk.chunk_id))
    chunk.text = text
    chunk.payload.update(texto=text, capitulo_titulo=title)
    return chunk


def test_markers_repeated_keep_ingestion_order_and_document(synthetic):
    path, _ = synthetic
    body = register(path, "art_4_cuerpo", "reglamento", 4, 1, 1, "Artículo 4")
    first = register(path, "art_4_inc_a", "reglamento", 4, 1, 1, "Artículo 4, Inciso a", literal="a")
    second = register(path, "art_4_inc_b", "reglamento", 4, 1, 1, "Artículo 4, Inciso b", literal="b")
    repeat = register(path, "art_4_inc_a_bis", "reglamento", 4, 1, 1, "Artículo 4, Inciso a", literal="a")
    par = register(path, "art_4_par_único", "reglamento", 4, 1, 1, "Artículo 4, Parágrafo único")
    register(path, "exterior", "reglamento", 4, 1, 1, "Artículo 4", "nueva")
    other = register(path, "mismo-numero", "reglamento", 4, 1, 1, "Artículo 4")
    with closing(db.get_connection(path)) as conn, conn:
        conn.execute("UPDATE chunks SET document_id='nueva' WHERE id=?", (other.chunk_id,))
    ordered = expand_normative_context([repeat], path, "plantilla")
    assert [c.chunk_id for c in ordered] == [c.chunk_id for c in [body, first, second, repeat, par]]


def test_selective_enumeration_rescues_list_and_condition_beyond_seeds(synthetic, monkeypatch):
    path, retriever = synthetic
    body = set_text(path, register(path, "clasificacion", "reglamento", 41, 1, 1, "Artículo 41"),
                    "Las categorías disponibles son las siguientes:", "Categorías disponibles")
    literals = [register(path, f"clase-{letter}", "reglamento", 41, 1, 1, f"Artículo 41, Inciso {letter}", literal=letter)
                for letter in "abc"]
    constraint = register(path, "limite", "reglamento", 42, 2, 2, "Artículo 42")
    exception = set_text(path, register(path, "limite_par_único", "reglamento", 42, 2, 2,
                                       "Artículo 42, Parágrafo único"),
                         "Se admiten tres bajo los criterios de este artículo.")
    decoy = set_text(path, register(path, "ruido", "reglamento", 43, 1, 1, "Artículo 43"),
                     "Requisitos de acceso a varios programas.", "Requisitos de acceso")
    register(path, "ruido-a", "reglamento", 43, 1, 1, "Artículo 43, Inciso a", literal="a")
    monkeypatch.setattr(retriever, "_semantic_search", lambda *_: [decoy, exception])
    monkeypatch.setattr(retriever, "_lexical_search", lambda *_: [])
    result = retriever.retrieve("¿Cuáles son las categorías disponibles? ¿Cuántos pueden integrar los equipos?",
                                ["plantilla"])
    assert result.seeds == [decoy, exception]
    assert [g.reason for g in result.structural_groups] == ["enumeration", "condition"]
    generator = NormativeGenerator(config=Settings(RAG_MAX_CONTEXT_CHUNKS=6, LLM_PROVIDER="ollama",
                                                 RAG_TOKEN_ESTIMATION="bytes"))
    selected = generator.select_context("Pregunta de prueba", result.chunks,
                                        structural_groups=tuple(result.structural_groups))
    assert [c.chunk_id for c in selected.chunks] == [c.chunk_id for c in [body, *literals, constraint, exception]]
    assert not any(c.chunk_id == "ruido-a" for c in result.chunks)


def test_large_article_withholds_incomplete_enumeration_and_keeps_other_article(synthetic, monkeypatch):
    path, retriever = synthetic
    body = register(path, "comite", "reglamento", 26, 1, 1, "Artículo 26")
    members = [register(path, f"comite-{letter}", "reglamento", 26, 1, 1, f"Artículo 26, Inciso {letter}", literal=letter)
               for letter in "abcdefghijklmno"]
    other = register(path, "requisito-53", "reglamento", 53, 2, 2, "Artículo 53")
    monkeypatch.setattr(retriever, "_semantic_search", lambda *_: [other])
    monkeypatch.setattr(retriever, "_lexical_search", lambda *_: [])
    retriever.top_k = 17
    query = "¿Cuáles son todas las funciones del artículo 26? ¿Qué requisito se aplica aparte?"
    result = retriever.retrieve(query, ["plantilla"])
    groups = tuple(result.structural_groups)
    assert set(groups[0].required_ids) == {c.chunk_id for c in [body, *members]}
    generator = NormativeGenerator(config=Settings(RAG_MAX_CONTEXT_CHUNKS=14, LLM_PROVIDER="ollama",
                                                 RAG_TOKEN_ESTIMATION="bytes"))
    for chunks in ([body, *members, other], [c for c in result.chunks if c.chunk_id != "comite-a"]):
        selected = generator.select_context(query, chunks, structural_groups=groups)
        assert [c.chunk_id for c in selected.chunks] == [other.chunk_id]
        assert groups[0].unit in selected.incomplete_units


def test_literal_question_keeps_parent_and_does_not_expand_neighbor(synthetic, monkeypatch):
    from normativa.generation.citations import build_citations

    path, retriever = synthetic
    body = register(path, "requisitos-52", "reglamento", 52, 1, 1, "Artículo 52")
    register(path, "requisitos-52-a", "reglamento", 52, 1, 1, "Artículo 52, Inciso a", literal="a")
    target = register(path, "requisitos-52-b", "reglamento", 52, 2, 2, "Artículo 52, Inciso b", literal="b")
    neighbor = register(path, "requisitos-53", "reglamento", 53, 2, 2, "Artículo 53")
    monkeypatch.setattr(retriever, "_semantic_search", lambda *_: [neighbor])
    monkeypatch.setattr(retriever, "_lexical_search", lambda *_: [])
    result = retriever.retrieve("¿Qué establece el literal b del artículo 52?", ["plantilla"])
    assert [c.chunk_id for c in result.chunks] == [body.chunk_id, target.chunk_id, neighbor.chunk_id]
    assert result.structural_groups[0].required_ids == (body.chunk_id, target.chunk_id)
    citation, = build_citations(result.chunks, [target.chunk_id])
    assert (citation.chunk_id, citation.page_start, citation.articulo_numero) == (target.chunk_id, 2, 52)


def test_independent_query_does_not_discover_unrelated_lists(synthetic, monkeypatch):
    path, retriever = synthetic
    body = set_text(path, register(path, "novedad", "reglamento", 50, 1, 1, "Artículo 50"),
                    "El producto es obligatorio en todas las modalidades.")
    set_text(path, register(path, "modalidades", "reglamento", 51, 1, 1, "Artículo 51"),
             "Las modalidades son las siguientes:", "Modalidades del trabajo")
    register(path, "modalidades-a", "reglamento", 51, 1, 1, "Artículo 51, Inciso a", literal="a")
    monkeypatch.setattr(retriever, "_semantic_search", lambda *_: [body])
    monkeypatch.setattr(retriever, "_lexical_search", lambda *_: [])
    result = retriever.retrieve("¿Es obligatorio el producto en todas las modalidades?", ["plantilla"])
    assert result.chunks == [body]
    assert not result.structural_groups


def test_budget_rejects_atomic_list_but_retains_independent_evidence(synthetic):
    from normativa.retrieval.models import StructuralGroup

    path, _ = synthetic
    body = register(path, "lista-cuerpo", "reglamento", 20, 1, 1, "Artículo 20")
    literal = set_text(path, register(path, "lista-a", "reglamento", 20, 1, 1, "Artículo 20, Inciso a", literal="a"),
                       "X" * 9000)
    other = register(path, "apartado", "reglamento", 21, 1, 1, "Artículo 21")
    group = StructuralGroup(structural_unit(body), (body.chunk_id, literal.chunk_id), "enumeration")
    generator = NormativeGenerator(config=Settings(LLM_PROVIDER="ollama", RAG_TOKEN_ESTIMATION="bytes"))
    selected = generator.select_context("Pregunta de prueba", [body, literal, other], structural_groups=(group,))
    assert selected.chunks == [other]
    assert selected.omitted_by_budget == ["lista-cuerpo", "lista-a"]
    assert group.unit in selected.incomplete_units


def test_seed_selection_prioritizes_supported_units_across_versions(synthetic):
    from normativa.generation.providers import SimulatedLLMProvider

    path, retriever = synthetic
    first = register(path, "actividad", "actividad_procedimiento", 6, 7, 7, "P-X, 7.1 Actividad 6")
    near = set_text(path, register(
        path, "actividad-previa", "actividad_procedimiento", 5, 7, 7, "P-X, 7.1 Actividad 5",
    ), "Texto accesorio. " * 220)
    template = set_text(path, register(path, "plantilla-extensa", "formato_seccion", 1, 1, 1, "Plantilla"),
                        "Campos de la plantilla. " * 200)
    rule = register(path, "regla", "reglamento", 71, 1, 1, "Artículo 71", "antigua")
    condition = register(path, "condicion", "reglamento", 71, 2, 2, "Artículo 71, Parágrafo 1", "antigua",
                         paragraph="1")
    exception = register(path, "excepcion", "reglamento", 71, 3, 3, "Artículo 71, Parágrafo 2", "antigua",
                         paragraph="2")
    register(path, "otra-version", "reglamento", 71, 3, 3, "Artículo 71, Parágrafo 2", "nueva", paragraph="2")
    seeds = [first, template, rule, condition]
    candidates = retriever._context_order(seeds)
    assert exception.chunk_id in {chunk.chunk_id for chunk in candidates}
    assert "otra-version" not in {chunk.chunk_id for chunk in candidates}
    config = Settings(_env_file=None, RAG_CONTEXT_TOKENS=5500, RAG_TOKEN_ESTIMATION="bytes")
    generator = NormativeGenerator(config=config, provider=SimulatedLLMProvider())
    selection = generator.select_context(
        "¿Qué regla aplica?", candidates, seed_ids=tuple(chunk.chunk_id for chunk in seeds),
    )
    assert [chunk.chunk_id for chunk in selection.chunks] == [
        first.chunk_id, rule.chunk_id, condition.chunk_id, exception.chunk_id,
    ]
    assert set(selection.omitted_by_budget) == {near.chunk_id, template.chunk_id}
    assert structural_unit(rule) not in selection.incomplete_units
