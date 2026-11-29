"""Coherencia del contrato corregido y límites de la segunda inferencia."""
from __future__ import annotations

import json

import httpx
import pytest

from normativa.config import Settings
from normativa.generation.providers import OllamaProvider
from scripts.diagnosticar_rag import diagnose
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
        assert result["status"] == "technical_error" and len(provider.requests) == 1
        assert result[stage]["validation"]["code"] == ("invalid_json" if stage == "generation" else "token_budget")
        assert result["verification"]["state"] == ("not_run" if stage == "generation" else "error")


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
    assert result["status"] == "technical_error" and not result["backend_response"]["abstained"]
