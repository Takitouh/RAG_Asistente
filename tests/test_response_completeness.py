"""Replays offline del estado público. El proveedor simulado no evalúa el prompt."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from normativa.config import Settings
from normativa.generation.generator import NormativeGenerator, ResponseStatus
from normativa.generation.providers import SimulatedLLMProvider
from normativa.generation.rag_service import RAGService
from normativa.retrieval.context_expander import structural_unit
from normativa.retrieval.models import RetrievalResult, StructuralGroup
from normativa.tracing.db import get_trace
from test_etapa3_expansion_estructural import register, set_text
from test_etapa3_rag import synthetic  # noqa: F401


def output(status, answer="", refs=(), pending=(), reason=None):
    return json.dumps(dict(status=status, answer=answer, used_chunk_ids=list(refs),
                           unanswered_parts=list(pending), abstention_reason=reason))


def query(path, question, retrieved, raw, groups=(), *, verification=False):
    provider = Mock(wraps=SimulatedLLMProvider(raw))
    provider.provider_name, provider.model_name = "simulated", "simulation"
    settings = Settings(_env_file=None, LLM_PROVIDER="simulated", RAG_TOKEN_ESTIMATION="bytes",
                        RAG_VERIFICATION_ENABLED=verification)
    gen = NormativeGenerator(config=settings, provider=provider)
    retriever = Mock()
    retriever.retrieve.return_value = RetrievalResult("antigua", "Reglamento ficticio", chunks=retrieved,
                                                       structural_groups=list(groups))
    response = RAGService(retriever=retriever, generator=gen, db_path=path).query(question)
    assert provider.complete.call_count == int(bool(retrieved))
    retriever.retrieve.assert_called_once()
    trace = get_trace(response.trace_id, path)
    return response, json.loads(trace.diagnostics_json)


def article(path, number, text, *, version="antigua", literal=None, paragraph=None):
    suffix = f"inc_{literal}" if literal else f"par_{paragraph}" if paragraph else "cuerpo"
    metadata = register(path, f"{version}_art_{number}_{suffix}", "reglamento", number, 1, 1,
                        f"Artículo {number}, {suffix}", version, literal=literal, paragraph=paragraph)
    return set_text(path, metadata, f"Artículo {number}, {suffix}:\n{text}")


def group(members, reason="enumeration"):
    return StructuralGroup(structural_unit(members[0]), tuple(chunk.chunk_id for chunk in members), reason)


@pytest.mark.parametrize(("number", "version", "labels"), [
    (17, "antigua", ("Aleación", "Montaje")),
    (208, "plantilla", ("Arcilla", "Madera", "Fibra", "Acero", "Resina")),
])
def test_rc03_atomic_list_with_gap_and_independent_excerpt(synthetic, number, version, labels):
    path, _ = synthetic
    body = article(path, number, "Se admiten las clases siguientes.", version=version)
    literals = [article(path, number, title, version=version, literal=str(i + 1))
                for i, title in enumerate(labels)]
    requested = group([body, *literals])
    independent = article(path, number + 1, "El acta se archiva en el registro.", version=version)
    complement = group([independent], "condition")
    question = "¿Cuáles son las clases y dónde queda el acta?"
    # Simula que la lista ha sido retenida antes de llamar al proveedor.
    raw = output("complete", f"Estas son todas las clases permitidas.\n\n{independent.text}", ["REF-1"])
    response, diag = query(path, question, [body, *literals[:-1], independent], raw, [requested, complement])
    assert response.status == ResponseStatus.PARTIAL
    assert "Estas son todas" not in response.answer and "El acta se archiva en el registro." in response.answer
    assert response.unanswered_parts == [f"Queda pendiente la enumeración solicitada del artículo {number}."]
    assert [citation.chunk_id for citation in response.citations] == [independent.chunk_id]
    trace = diag["generation"]["completeness"]
    assert trace["action"] == "keep_verifiable_partial"
    assert trace["structural_gaps"][0]["missing_ids"] == list(requested.required_ids)
    retrieval_trace, _ = diag["retrieval"]["structural_groups"]
    assert retrieval_trace["missing_after_expansion"] == [literals[-1].chunk_id]
    assert retrieval_trace["withheld_during_selection"] == list(requested.required_ids[:-1])
    assert len(diag["generation"]["attempts"]) == 1

    # La misma unidad íntegra, con los mismos datos, no activa el control.
    raw = output("complete", ", ".join(labels), [f"REF-{i + 2}" for i in range(len(labels))])
    response, diag = query(path, "¿Cuáles son las clases?", [body, *literals], raw, [requested])
    assert response.status == ResponseStatus.COMPLETE and "completeness" not in diag["generation"]


def test_rc03_rejects_irrelevant_citation_and_does_not_borrow_other_version(synthetic):
    path, _ = synthetic
    root = article(path, 304, "Las series se enumeran a continuación.")
    # Existe la fila, pero la versión no figura entre las autorizadas.
    unauthorized = article(path, 304, "Serie avanzada", version="nueva", literal="a")
    irrelevant = article(path, 310, "El registro cierra los viernes.")
    requested = StructuralGroup(structural_unit(root), (root.chunk_id, unauthorized.chunk_id), "enumeration")
    response, diag = query(path, "¿Cuáles son las series?", [root, unauthorized, irrelevant],
                           output("complete", "Solo se permite la serie avanzada.", ["REF-1"]), [requested])
    assert response.status == ResponseStatus.INSUFFICIENT and not response.citations
    assert "Solo se permite" not in response.answer
    assert diag["retrieval"]["structural_groups"][0]["missing_after_authorization"] == [unauthorized.chunk_id]


@pytest.mark.parametrize(("question", "raw", "expected"), [
    ("¿Dónde se archiva el acta?", output("complete", "Se archiva en el registro.", ["REF-1"]), "complete"),
    ("¿Se destruye el acta?", output("complete", "No. El acta se archiva en el registro.", ["REF-1"]), "complete"),
    ("¿Dónde se archiva el acta y quién la firma?", output(
        "partial", "Se archiva en el registro.", ["REF-1"], ["¿Quién firma el acta?"]), "partial"),
    ("¿Dónde se archiva el acta y es obligatorio?", output(
        "complete", "Es obligatorio archivarla en el registro.", ["REF-1"]), "complete"),
    ("¿Cuánto cuesta la matrícula?", output(
        "out_of_scope", reason="La consulta no corresponde al alcance documental."), "out_of_scope"),
])
def test_rc04_rc05_and_other_states_preserve_irrelevant_incompleteness(synthetic, question, raw, expected):
    path, _ = synthetic
    fact = article(path, 602, "Es obligatorio archivar el acta en el registro.")
    other = article(path, 728, "Condiciones de uso.")
    optional = StructuralGroup(structural_unit(other), (other.chunk_id, "missing-reference"), "condition")
    response, trace = query(path, question, [fact], raw, [optional])
    assert response.status == expected
    assert "completeness" not in trace["generation"]


@pytest.mark.xfail(strict=True, reason="RC01: una omisión de alcance narrativo no prueba un faltante estructural")
def test_rc01_general_practice_only_should_be_partial(synthetic):
    path, _ = synthetic
    archive = Path("docs/iteracion_02/03_motor_rag/contexto_conversacional/registros_validacion_gemini.json")
    question = "¿Quién asigna el director y en qué momento?"
    historical = next(row for row in json.loads(archive.read_text())["conversaciones_gemini"] if row["query"] == question)
    practice = [article(path, 700 + index, item["texto_fragmento"])
                for index, item in enumerate(historical["respuesta"]["citations"])]
    response, _ = query(path, question, practice,
                        output("complete", historical["respuesta"]["answer"], ["REF-1", "REF-2"]))
    assert response.status == ResponseStatus.PARTIAL


@pytest.mark.xfail(strict=True, reason="RC02: evidencia presente con omisión semántica en la salida")
def test_rc02_ignoring_available_membership_should_be_partial(synthetic):
    path, _ = synthetic
    archive = Path("docs/iteracion_02/03_motor_rag/evidencias/recomendacion-03/c68a5a0/recuperacion-despues.json")
    case = json.loads(archive.read_text())["cases"]["LE04"]
    required = [row for row in case["final_context"] if row["id"] in case["expected_ids"]]
    evidence = [article(path, row["article"], row["text"], literal=row["literal"],
                        paragraph="único" if "_par_" in row["id"] else None) for row in required]
    response, _ = query(path, case["question"], evidence,
                        output("complete", "Las modalidades son Proyecto de Investigación, Desarrollo Tecnológico, "
                               "Monografía, Seminario, Práctica y Emprendimiento.",
                               [f"REF-{i}" for i in range(1, 8)]),
                        [group(evidence[:7]), group(evidence[7:], "condition")])
    assert response.status == ResponseStatus.PARTIAL


def test_format_sections_keep_their_own_page_range(synthetic):
    path, _ = synthetic
    title = register(path, "plantilla-91-cuerpo", "formato_seccion", 91, 1, 1, "Sección 91")
    entry = register(path, "plantilla-91-paso", "formato_seccion", 91, 1, 1, "Sección 91, campo", literal="iv")
    unrelated = register(path, "plantilla-91-otra", "formato_seccion", 91, 2, 2, "Sección 91, otra página")
    parts = group([title, entry])
    question = "¿Cuáles son los campos de la sección?"
    raw = output("complete", "Estos son todos los campos.", ["REF-1"])
    incomplete, trace = query(path, question, [title, unrelated], raw, [parts])
    assert incomplete.status == ResponseStatus.INSUFFICIENT
    assert trace["generation"]["completeness"]["action"] == "abstain_on_structural_gap"
    complete, trace = query(path, question, [title, entry, unrelated], raw, [parts])
    assert complete.status == ResponseStatus.COMPLETE
    assert "completeness" not in trace["generation"]


def test_faltante_objetivo_impide_verificacion(synthetic):
    path, _ = synthetic
    root = article(path, 907, "Existen categorías enumeradas.")
    missing = article(path, 907, "Categoría variable.", literal="z")
    requested = group([root, missing])
    independent = article(path, 908, "El acta se conserva.")
    response, diagnostics = query(path, "¿Cuáles son las categorías y dónde queda el acta?", [root, independent],
                                  output("complete", independent.text, ["REF-1"]),
                                  [requested, group([independent], "condition")], verification=True)
    assert response.status == ResponseStatus.PARTIAL
    assert diagnostics["verification"]["state"] == "not_run"
