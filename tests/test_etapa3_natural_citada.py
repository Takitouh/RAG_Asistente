"""Contrato natural, trazabilidad y adaptación pública de la etapa 3."""
from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from normativa.api.query import get_rag_service, query_router
from normativa.config import Settings
from normativa.generation.generator import NormativeGenerator
from normativa.generation.natural_cited import parse_natural_cited
from normativa.generation.providers import GenerationCompletion, GenerationError
from normativa.generation.rag_service import RAGService
from normativa.retrieval.models import RetrievedChunk
from scripts.diagnosticar_rag import ManualRetriever, diagnose
from test_etapa3_contextual import fictional_db


def refs():
    return {
        "REF-1": RetrievedChunk("primero", "v1", 0, {}, "Primero.", "Página 1"),
        "REF-10": RetrievedChunk("decimo", "v1", 0, {}, "Décimo.", "Página 2"),
    }


def test_ordena_y_deduplica_por_identidad_sin_confundir_alias():
    metrics = {}
    result = parse_natural_cited(
        "complete\r\nPrimera afirmación [REF-10]. Otra [REF-1] [REF-10].", refs(), metrics,
    )
    assert result.chunk_ids == ["decimo", "primero"]
    assert result.answer == "Primera afirmación [1]. Otra [2] [1]."
    assert metrics["extracted_references"] == ["REF-10", "REF-1", "REF-10"]


@pytest.mark.parametrize(("raw", "code"), [
    ("El texto [REF-1].", "natural_status"),
    ("technical_error\nEl texto [REF-1].", "natural_status"),
    ("desconocido\nEl texto [REF-1].", "natural_status"),
    ("complete", "natural_body"),
    ("complete\ncomplete\nEl texto [REF-1].", "natural_body"),
    ("complete\n**partial**\nEl texto [REF-1].", "natural_body"),
    ("complete\nEstado: partial\nEl texto [REF-1].", "natural_body"),
    ("complete\n<b>Texto</b> [REF-1].", "natural_body"),
    ("complete\nTexto [2] [REF-1].", "natural_body"),
    ("complete\nTexto \u202e [REF-1].", "natural_body"),
    ("complete\nTexto REF-1.", "reference_syntax"),
    ("complete\nTexto [REF-01].", "reference_syntax"),
    ("complete\nTexto [REF-1, REF-10].", "reference_syntax"),
    ("complete\nTexto [[REF-1]].", "reference_syntax"),
    ("complete\nTexto [REF-11].", "reference_outside_context"),
    ("complete\nSolo hay texto.", "field_incoherence"),
    ("complete\n[REF-1].", "field_incoherence"),
    ("complete\nTexto [REF-1].\nSin respaldo: otra pregunta.", "field_incoherence"),
    ("complete\nTexto [REF-1]. Sin respaldo: otra pregunta.", "field_incoherence"),
    ("partial\nTexto [REF-1].", "field_incoherence"),
    ("partial\nTexto [REF-1].\nSin respaldo:\nSin respaldo: requisito.", "field_incoherence"),
    ("partial\nTexto [REF-1].\nSin respaldo: plazo [REF-1].", "field_incoherence"),
    ("out_of_scope\nMotivo [REF-1].", "field_incoherence"),
    ("insufficient_evidence\n[REF-1]", "field_incoherence"),
])
def test_rechaza_salidas_invalidas(raw, code):
    with pytest.raises(GenerationError) as exc:
        parse_natural_cited(raw, refs(), {})
    assert exc.value.code == code


class Provider:
    provider_name = model_name = "simulated"

    def __init__(self, text):
        self.text = text
        self.requests = []

    def complete(self, request):
        self.requests.append(request)
        return GenerationCompletion(self.text, 100, 30, "stop")


@pytest.mark.parametrize(("raw", "status", "expected_pending"), [
    ("complete\nCuatro jornadas [REF-1].", "complete", []),
    ("partial\nCuatro jornadas [REF-1].\nSin respaldo: ¿Cuál es el horario?", "partial", ["¿Cuál es el horario?"]),
    ("insufficient_evidence\nLa evidencia carece de horario.", "insufficient_evidence", []),
    ("out_of_scope\nLa consulta excede el ámbito.", "out_of_scope", []),
])
def test_diagnostico_y_contrato_publico(fictional_db, raw, status, expected_pending):
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_GENERATION_CONTRACT="natural_cited",
                      RAG_VERIFICATION_ENABLED=False)
    provider = Provider(raw)
    question = "¿Cuánto dura la custodia y cuál es el horario?"
    ids = ["excepcion", "recomendacion"]
    report = diagnose(config, question, chunk_ids=ids, provider=provider)
    assert report["status"] == status and report["unanswered_parts"] == expected_pending
    g = report["generation"]
    assert len(provider.requests) == 1 and "format" not in g["request"]
    assert g["raw_content"] == raw and g["processed"]["status"] == status
    assert report["verification"]["state"] == "not_run"

    app = FastAPI()
    app.include_router(query_router)
    traces = []
    app.dependency_overrides[get_rag_service] = lambda: RAGService(
        retriever=ManualRetriever(config, ids), generator=NormativeGenerator(config=config, provider=provider),
        db_path=fictional_db, trace_sink=traces.append,
    )
    response = TestClient(app).post("/api/query", json={"query": question})
    assert response.status_code == 200 and len(traces) == 1
    result = response.json()
    assert result["status"] == status and "REF-" not in result["answer"]
    assert "generation" not in result and "Sin respaldo:" not in result["answer"]
    if status in {"complete", "partial"}:
        assert result["answer"].startswith("Cuatro jornadas [1].")
        assert "chunk_id" not in result["citations"][0]
        assert [citation["chunk_id"] for citation in json.loads(traces[0].citations_json)] == ["excepcion"]
        assert result["citations"][0]["texto_fragmento"] == report["context"][0]["text"]
        if status == "partial":
            assert "\n\nSin respaldo documental: ¿Cuál es el horario?" in result["answer"]
    else:
        assert result["abstained"] and result["abstention_reason"] and not result["citations"]
    assert not json.loads(traces[0].diagnostics_json)["generation"].get("raw_content")


def test_error_controlado_y_referencia_no_entregada(fictional_db):
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_GENERATION_CONTRACT="natural_cited")
    result = diagnose(config, "¿Cuánto dura la custodia?", chunk_ids=["excepcion"],
                      provider=Provider("complete\nCuatro jornadas [REF-2]."))
    assert result["status"] == "technical_error"
    assert not result["backend_response"]["abstained"] and not result["citations"]
    assert result["generation"]["validation"]["code"] == "reference_outside_context"
    assert result["generation"]["extracted_references"] == ["REF-2"]


def test_natural_citado_impide_verificacion_y_thinking():
    for overrides in (
        {"RAG_VERIFICATION_ENABLED": True}, {"LLM_THINKING": "on"},
        {"LLM_MODEL": "qwen3:8b", "LLM_THINKING": "default"},
    ):
        with pytest.raises(ValueError, match="una inferencia"):
            NormativeGenerator(config=Settings(RAG_GENERATION_CONTRACT="natural_cited", **overrides))
