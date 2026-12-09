"""Coherencia del contrato corregido y límites de la segunda inferencia."""
from __future__ import annotations

import json

import httpx
import pytest

from normativa.config import Settings
from normativa.generation.providers import OllamaProvider
from scripts.diagnosticar_rag import diagnose
from test_etapa3_rag import synthetic  # noqa: F401
from test_etapa3_contextual import fictional_db  # noqa: F401


def output(status="complete", text="Cuatro jornadas.", refs=None, pending=None, reason=None):
    return {"status": status, "answer": text, "used_chunk_ids": ["REF-1"] if refs is None else refs,
            "unanswered_parts": [] if pending is None else pending, "abstention_reason": reason}


QUESTION = "¿Cuánto dura la custodia?"
ABSTAIN = output("insufficient_evidence", "", [], reason="La evidencia no permite responder.")
OUT_OF_SCOPE = output("out_of_scope", "", [], reason="La consulta está fuera del ámbito.")


class QueueProvider:
    model_name = provider_name = "simulated"

    def __init__(self, *responses):
        self.responses = iter(responses)
        self.requests = []

    def complete(self, request):
        self.requests.append(request)
        reply = next(self.responses)
        return reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)


@pytest.mark.parametrize(("reply", "expected", "code"), [
    (output(), "complete", None),
    (output("partial", pending=["¿Cuál es el horario?"]), "partial", None),
    (ABSTAIN, "insufficient_evidence", None),
    (OUT_OF_SCOPE, "out_of_scope", None),
    ({**ABSTAIN, "unanswered_parts": [QUESTION]}, "insufficient_evidence", None),
    ({**ABSTAIN, "unanswered_parts": ["Dura veinte jornadas."]}, "technical_error", "field_incoherence"),
    ({**ABSTAIN, "used_chunk_ids": ["REF-1"]}, "technical_error", "field_incoherence"),
    (output(refs=["REF-9"]), "technical_error", "reference_outside_context"),
    (output("partial", refs=["REF-9"], pending=["¿Cuál es el horario?"]), "technical_error", "reference_outside_context"),
    (output(pending=["¿Qué falta?"]), "technical_error", "field_incoherence"),
    (output("partial", "", refs=[], pending=[QUESTION]), "technical_error", "field_incoherence"),
    ("{", "technical_error", "invalid_json"),
])
def test_contrato_corregido(fictional_db, reply, expected, code):  # noqa: F811
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_GENERATION_CONTRACT="corrected",
                      RAG_VERIFICATION_ENABLED=False)
    provider = QueueProvider(reply)
    result = diagnose(config, QUESTION, chunk_ids=["excepcion"], provider=provider)
    assert result["status"] == expected and len(provider.requests) == 1
    validation = result["generation"]["validation"]
    assert validation["accepted"] == (code is None) and validation.get("code") == code
    if code:
        assert not result["backend_response"]["abstained"] and not result["citations"]


@pytest.mark.parametrize(("preliminary", "verdict", "expected", "code"), [
    (output(), {"decision": "keep"}, "complete", None),
    (ABSTAIN, {"decision": "keep"}, "insufficient_evidence", None),
    (output(), {"decision": "abstain", "replacement": OUT_OF_SCOPE}, "out_of_scope", None),
    (output(), {"decision": "correct", "replacement": output("partial", refs=["REF-2"],
                                                             pending=["¿Cuál es el horario?"])}, "partial", None),
    (output(), {"decision": "correct", "replacement": output(refs=["REF-3"])}, "technical_error",
     "reference_outside_context"),
    (output(), {"decision": "keep", "replacement": output()}, "technical_error", "field_incoherence"),
    (output(), {"decision": "abstain", "replacement": output()}, "technical_error", "field_incoherence"),
    (output(), {"decision": "correct", "replacement": output("partial")}, "technical_error", "field_incoherence"),
    (output(), "{", "technical_error", "invalid_json"),
])
def test_verifica_solo_contexto_original(fictional_db, preliminary, verdict, expected, code):  # noqa: F811
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_GENERATION_CONTRACT="corrected",
                      RAG_VERIFICATION_ENABLED=True, RAG_VERIFICATION_TIMEOUT_SECONDS=39)
    provider = QueueProvider(preliminary, verdict)
    result = diagnose(config, QUESTION, chunk_ids=["excepcion", "recomendacion"], provider=provider)
    if preliminary["status"] != "complete":
        assert result["status"] == expected and len(provider.requests) == 1
        assert result["verification"]["state"] == "not_run"
        return
    if code in {"invalid_json", "field_incoherence"}:
        assert result["status"] == "complete" and len(provider.requests) == 2
        assert result["verification"]["state"] == "unavailable"
        assert result["citations"]
        return
    assert result["status"] == expected and len(provider.requests) == 2
    first, second = [json.loads(request.prompt) for request in provider.requests]
    assert second["consulta"] == first["consulta"]
    assert second["evidencia"] == first["evidencia"]
    assert second["respuesta_preliminar"] == preliminary
    assert provider.requests[1].timeout == 39
    assert result["generation"]["validation"]["accepted"]
    verification = result["verification"]
    assert verification["validation"].get("code") == code
    assert verification["state"] == ("error" if code else "validated")
    if code:
        assert not result["backend_response"]["abstained"] and not result["citations"]
        if isinstance(verdict, dict) and verdict.get("replacement", {}).get("status") == "partial":
            assert "replacement: La lista de pendientes" in verification["validation"]["reason"]
    elif expected == "partial":
        assert result["citations"][0]["chunk_id"] == "recomendacion"
    elif expected == "complete":
        assert result["response"] == preliminary["answer"] and verification["changed_fields"] == []


def test_fallo_inicial_y_presupuesto_impiden_segunda_llamada(fictional_db):  # noqa: F811
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_GENERATION_CONTRACT="corrected",
                      RAG_CONTEXT_TOKENS=10240, RAG_VERIFICATION_ENABLED=True, RAG_VERIFICATION_OUTPUT_TOKENS=9900)
    for raw, stage in (("{", "generation"), (output(), "verification")):
        provider = QueueProvider(raw)
        result = diagnose(config, QUESTION, chunk_ids=["excepcion"], provider=provider)
        assert result["status"] == ("complete" if stage == "verification" else "technical_error") and len(provider.requests) == 1
        assert result[stage]["validation"]["code"] == ("invalid_json" if stage == "generation" else "token_budget")
        assert result["verification"]["state"] == ("not_run" if stage == "generation" else "unavailable")


@pytest.mark.parametrize("error_code", ["provider_communication", "incomplete_generation"])
@pytest.mark.parametrize("stage", ["generation", "verification"])
def test_fallos_reales_de_protocolo_simulados(fictional_db, monkeypatch, error_code, stage):  # noqa: F811
    sent = []

    def fake_post(url, *, json, timeout):
        sent.append(json)
        good = stage == "verification" and len(sent) == 1
        if not good and error_code == "provider_communication":
            raise httpx.ConnectError("Ollama inaccesible")
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "message": {"content": reply},
            "done": True, "done_reason": "stop" if good else "length",
        })

    reply = json.dumps(output())
    monkeypatch.setattr("normativa.generation.providers.httpx.post", fake_post)
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_GENERATION_CONTRACT="corrected",
                      RAG_VERIFICATION_ENABLED=True, RAG_TOKEN_ESTIMATION="bytes")
    result = diagnose(config, QUESTION, chunk_ids=["excepcion"],
                      provider=OllamaProvider("qwen2.5:7b", "http://localhost:11434", 10))
    assert len(sent) == (2 if stage == "verification" else 1)
    assert result[stage]["validation"]["code"] == error_code
    assert result["status"] == ("complete" if stage == "verification" else "technical_error") and not result["backend_response"]["abstained"]

@pytest.mark.parametrize("status,pending", [("partial", ["Horario pendiente"]), ("insufficient_evidence", [])])
def test_verificador_omite_estados_no_completos(fictional_db, status, pending):
    preliminary = output(status, pending=pending) if status == "partial" else ABSTAIN
    provider = QueueProvider(preliminary)
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_VERIFICATION_ENABLED=True)
    result = diagnose(config, QUESTION, chunk_ids=["excepcion"], provider=provider)
    assert result["status"] == status
    assert len(provider.requests) == 1


def test_gemini_admite_verificacion_sin_inferencia():
    from normativa.generation.providers import get_llm_provider
    config = Settings(LLM_PROVIDER="gemini", LLM_MODEL="gemini-3.1-flash-lite",
                      GOOGLE_API_KEY="synthetic-test", RAG_GENERATION_CONTRACT="legacy",
                      RAG_VERIFICATION_ENABLED=True)
    assert get_llm_provider(config).provider_name == "gemini"

@pytest.mark.parametrize("pending", ["Falta precisar quién formaliza y cuándo.", "Falta responder el número de integrantes."])
def test_omisiones_semanticas_conservan_texto_util(fictional_db, pending):
    preliminary = output()
    corrected = output("partial", pending=[pending])
    provider = QueueProvider(preliminary, {"decision": "correct", "replacement": corrected})
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_VERIFICATION_ENABLED=True)
    result = diagnose(config, QUESTION, chunk_ids=["excepcion"], provider=provider)
    assert result["status"] == "partial"
    assert result["response"] == preliminary["answer"] + "\n\n" + pending
    assert len(provider.requests) == 2
    assert result["verification"]["unanswered_parts"] == [pending]

@pytest.mark.parametrize("failure", ["provider_communication", "invalid_json", "corpus_changed", "retry"])
def test_verificacion_unica_y_fallos_conservadores(fictional_db, failure):
    import sqlite3
    from normativa.generation.providers import GenerationError
    from normativa.generation.generator import NormativeGenerator
    from normativa.generation.rag_service import RAGService
    from scripts.diagnosticar_rag import ManualRetriever

    class Provider(QueueProvider):
        def complete(self, request):
            self.requests.append(request)
            number = len(self.requests)
            if failure == "retry" and number == 1:
                raise GenerationError("503 simulado", code="provider_communication", transient=True)
            verification = number == (3 if failure == "retry" else 2)
            if verification:
                if failure == "provider_communication":
                    raise GenerationError("503 simulado", code=failure, transient=True)
                if failure == "invalid_json":
                    return "{"
                if failure == "corpus_changed":
                    with sqlite3.connect(fictional_db) as conn:
                        conn.execute("UPDATE versions SET is_active=0")
                return json.dumps({"decision": "keep"})
            return json.dumps(output())

    provider = Provider()
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_VERIFICATION_ENABLED=True)
    service = RAGService(retriever=ManualRetriever(config, ["excepcion"]), db_path=fictional_db,
                         generator=NormativeGenerator(config=config, provider=provider))
    result = service.query(QUESTION)
    assert len(provider.requests) == (3 if failure == "retry" else 2)
    assert result.status == ("technical_error" if failure == "corpus_changed" else "complete")
    if failure == "corpus_changed":
        assert not result.citations


def test_vs07_aclaracion_no_verifica(fictional_db, monkeypatch):
    from normativa.generation.conversation import ContextDecision
    from normativa.generation.generator import NormativeGenerator
    from normativa.generation.rag_service import RAGService
    from scripts.diagnosticar_rag import ManualRetriever
    monkeypatch.setattr("normativa.generation.rag_service.contextualize", lambda *a, **kw:
                        ContextDecision(action="clarify", standalone_query=None,
                                        clarification="¿A qué trámite te refieres?"))
    provider = QueueProvider()
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_VERIFICATION_ENABLED=True)
    service = RAGService(retriever=ManualRetriever(config, ["excepcion"]), db_path=fictional_db,
                         generator=NormativeGenerator(config=config, provider=provider))
    result = service.query("¿En qué momento corresponde?")
    assert result.status == "clarification"
    assert result.verification_status == "not_applicable"
    assert not provider.requests


def test_vs11_plazo_agotado_no_inicia_verificacion(fictional_db, monkeypatch):
    from normativa.generation.rag_service import GenerationTimeout
    class ExpiringProvider(QueueProvider):
        def complete(self, request):
            reply = super().complete(request)
            def expired(deadline):
                raise GenerationTimeout("Plazo agotado simulado", code="timeout")
            monkeypatch.setattr("normativa.generation.rag_service._remaining", expired)
            return reply
    config = Settings(SQLITE_PATH=str(fictional_db), RAG_VERIFICATION_ENABLED=True)
    provider = ExpiringProvider(output())
    result = diagnose(config, QUESTION, chunk_ids=["excepcion"], provider=provider)
    assert result["status"] == "technical_error"
    assert len(provider.requests) == 1
    assert result["verification"]["state"] == "not_run"

@pytest.mark.parametrize("case,pending", [
    ("RC01", "Falta cubrir la asignación general, formalización y diferencias pertinentes."),
    ("RC02", "Falta responder el número de integrantes y sus condiciones."),
    ("RC02", None),
])
def test_vs01_vs02_replays_originales(synthetic, case, pending):
    from pathlib import Path
    from test_response_completeness import article
    from normativa.generation.generator import NormativeGenerator
    from normativa.generation.rag_service import RAGService
    from normativa.retrieval.models import RetrievalResult
    from unittest.mock import Mock
    archive = Path("docs/iteracion_02/03_motor_rag/evidencias/recomendacion-04/validacion-real-9516803")
    record = json.loads((archive / (case + ".json")).read_text())
    path, _ = synthetic
    citations = record["response"]["citations"]
    evidence = [article(path, 1000+i, c["texto_fragmento"]) for i, c in enumerate(citations)]
    answer = record["response"]["answer"]
    if case == "RC02" and pending:
        answer = answer.split("Respecto a la cantidad")[0].strip()
    refs = [f"REF-{i+1}" for i in range(len(evidence))]
    preliminary = output(text=answer, refs=refs)
    corrected = output("partial", text=answer, refs=refs, pending=[pending])
    verdict = {"decision": "correct", "replacement": corrected} if pending else {"decision": "keep"}
    provider = QueueProvider(preliminary, verdict)
    config = Settings(_env_file=None, RAG_VERIFICATION_ENABLED=True, RAG_TOKEN_ESTIMATION="bytes")
    retriever = Mock()
    retriever.retrieve.return_value = RetrievalResult("antigua", "Ficticio", chunks=evidence)
    service = RAGService(retriever=retriever, db_path=path,
                         generator=NormativeGenerator(config=config, provider=provider))
    result = service.query(record["question"])
    assert result.status == ("partial" if pending else "complete")
    assert result.unanswered_parts == ([pending] if pending else [])
    assert result.answer.startswith(answer)
    assert len(provider.requests) == 2
    retriever.retrieve.assert_called_once()
    request = json.loads(provider.requests[-1].prompt)
    assert request["pregunta_original"] == record["question"]
    assert request["evidencia"] == json.loads(provider.requests[0].prompt)["evidencia"]

@pytest.mark.parametrize("failure", ["provider_unavailable", "timeout", "quota", "invalid_json", "schema_violation", "token_budget", "verification_time", "retry_then_failure"])
def test_vf_respuesta_util_conservada(fictional_db, monkeypatch, failure):
    from normativa.generation.providers import GenerationError
    from normativa.generation.generator import NormativeGenerator
    from normativa.generation.rag_service import RAGService
    from scripts.diagnosticar_rag import ManualRetriever
    class Provider(QueueProvider):
        def complete(self, request):
            self.requests.append(request)
            count = len(self.requests)
            if failure == "retry_then_failure" and count == 1:
                raise GenerationError("503 simulado", code="provider_unavailable", transient=True)
            generation_call = 2 if failure == "retry_then_failure" else 1
            if count == generation_call:
                if failure == "verification_time":
                    monkeypatch.setattr("normativa.generation.rag_service._remaining", lambda _: 0.5)
                return json.dumps(output())
            raise GenerationError("Fallo simulado", code="provider_unavailable" if failure == "retry_then_failure" else failure)
    config = Settings(_env_file=None, RAG_VERIFICATION_ENABLED=True)
    provider = Provider()
    service = RAGService(retriever=ManualRetriever(config.model_copy(update={"SQLITE_PATH":str(fictional_db)}), ["excepcion"]),
                         db_path=fictional_db, generator=NormativeGenerator(config=config, provider=provider))
    result = service.query(QUESTION)
    assert result.status == "complete" and result.verification_status == "unavailable"
    assert result.answer == output()["answer"] and result.citations
    assert not result.unanswered_parts
    assert len(provider.requests) == (3 if failure == "retry_then_failure" else 1 if failure == "verification_time" else 2)
