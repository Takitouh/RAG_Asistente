"""Controles de Thinking, texto natural y bancos locales."""
from __future__ import annotations

import json

import httpx
import pytest

from normativa.config import Settings
from normativa.generation.providers import (
    GenerationError, GenerationRequest, OllamaProvider, ollama_supports_thinking,
)
from scripts.diagnosticar_rag import diagnose_natural, main, read_bank
from test_etapa3_contextual import fictional_db


@pytest.mark.parametrize(("mode", "support"), [("off", True), ("on", True), ("default", False), ("on", False)])
def test_thinking_se_negocia_y_excluye_razonamiento(monkeypatch, mode, support):
    ollama_supports_thinking.cache_clear()
    calls = []

    def post(url, *, json, timeout):
        calls.append((url, json))
        payload = {"capabilities": ["thinking"] if support else ["completion"]} if url.endswith("/show") else {
            "message": {"content": "<think>contenido reservado</think> final", "thinking": "contenido reservado"},
            "done": True, "done_reason": "stop", "prompt_eval_count": 20, "eval_count": 8,
        }
        return httpx.Response(200, request=httpx.Request("POST", url), json=payload)

    monkeypatch.setattr("normativa.generation.providers.httpx.post", post)
    provider = OllamaProvider("prueba", "http://localhost:11434", 5, mode)
    capture = {}
    request = GenerationRequest("Sistema", "Consulta", {}, 10240, 1400, capture=capture)
    if mode != "default" and not support:
        with pytest.raises(GenerationError) as error:
            provider.complete(request)
        assert error.value.code == "thinking_unsupported"
        assert len(calls) == 1 and calls[0][0].endswith("/show") and "request" not in capture
    else:
        assert provider.complete(request).text == " final"
        assert capture["request"] == calls[-1][1]
        if mode == "default":
            assert len(calls) == 1 and "think" not in calls[-1][1]
        else:
            assert len(calls) == 2 and calls[-1][1]["think"] is (mode == "on")
        assert capture["thinking_configuration"]["reasoning_present"]
        assert "contenido reservado" not in str(capture)
    ollama_supports_thinking.cache_clear()


def test_natural_reutiliza_evidencia_y_no_escribe_trazas(fictional_db, monkeypatch, tmp_path):
    from normativa.corpus.db import get_connection

    sent = []

    def post(url, *, json, timeout):
        sent.append(json)
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "message": {"content": "Cuatro jornadas (REF-1)."}, "done": True, "done_reason": "stop",
        })

    monkeypatch.setattr("normativa.generation.providers.httpx.post", post)
    config = Settings(SQLITE_PATH=str(fictional_db), LLM_THINKING="default", RAG_TOKEN_ESTIMATION="bytes")
    result = diagnose_natural(config, "¿Cuánto dura la custodia?", ["excepcion"])
    assert not result["validated"] and result["status"] == "diagnostic_text"
    assert "format" not in sent[0] and not sent[0]["truncate"]
    assert json.loads(sent[0]["messages"][1]["content"])["evidencia"][0]["texto"] == result["context"][0]["text"]
    with pytest.raises(ValueError, match="autorizado"):
        diagnose_natural(config, "¿Cuánto dura la custodia?", ["inexistente"])
    assert len(sent) == 1
    with get_connection(fictional_db) as conn:
        assert conn.execute("SELECT count(*) FROM traces").fetchone()[0] == 0

    bank = tmp_path / "casos.json"
    bank.write_text(json.dumps([{"id": "c1", "pregunta": "¿Cuánto dura la custodia?", "fragmentos": ["excepcion"]}]))
    from normativa.config import settings
    monkeypatch.setattr(settings, "RAG_TOKEN_ESTIMATION", "bytes")
    assert read_bank(bank)[0]["id"] == "c1"
    output = tmp_path / "resultado.json"
    assert main(["--db", str(fictional_db), "--salida", str(output), "lote", str(bank), "--formato", "natural"]) == 0
    assert json.loads(output.read_text())[0]["id"] == "c1"
    bank.write_text(json.dumps([
        {"id": "incorrecto", "pregunta": "¿Cuánto dura la custodia?", "fragmentos": ["inexistente"]},
        {"id": "correcto", "pregunta": "¿Cuánto dura la custodia?", "fragmentos": ["excepcion"]},
    ]))
    assert main(["--db", str(fictional_db), "--salida", str(output), "lote", str(bank), "--formato", "natural"]) == 1
    assert [row["status"] for row in json.loads(output.read_text())] == ["technical_error", "diagnostic_text"]
    with pytest.raises(SystemExit):
        main(["--db", str(fictional_db), "--salida", str(bank), "lote", str(bank)])
