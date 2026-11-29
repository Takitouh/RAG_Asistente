"""Regresiones de representación y diagnóstico local."""
from __future__ import annotations

import json
from contextlib import closing

import httpx
import pytest
from qdrant_client import QdrantClient

from normativa.config import Settings
from normativa.retrieval.embedding_context import STRATEGY, contextualize, snapshot
from scripts.diagnosticar_rag import diagnose, save_report
from test_etapa3_calidad import _corpus


@pytest.fixture
def fictional_db(tmp_path):
    path = tmp_path / "ficticio.db"
    with closing(QdrantClient(":memory:")) as store:
        _corpus(path, store, lambda _: [1.0, 0.0], extra_rules=[
            ("brazo", 71, None, None, "Artículo 71", "Solo si el sensor está a la sombra se exige:"),
            ("brazo-a", 71, None, "a", "Artículo 71 / Literal a", "Cable corto."),
        ])
    return path


def test_texto_contextual_determinista_y_aislado(fictional_db):
    original_rows = snapshot(fictional_db)
    rows = {row["id"]: row for row in original_rows}
    body = rows["brazo"]
    borrowed = {**body, "id": "otra", "version_id": "histórica", "texto": "Solo bajo lluvia."}
    collection = [*rows.values(), borrowed]
    generated = contextualize(collection, 600)
    assert generated == contextualize(collection[::-1], 600)
    literal = generated["brazo-a"]
    assert literal.text == "Cable corto."
    assert literal.embedding_text.startswith(literal.text)
    assert "está a la sombra" in literal.embedding_text and "lluvia" not in literal.embedding_text
    assert literal.sources["Artículo superior"] == "brazo"
    assert "3.2 Entrega del prisma" in generated["acuse"].embedding_text
    assert "Recepción de muestras" not in generated["acuse"].embedding_text

    no_parent = contextualize([rows["brazo-a"], borrowed], 600)["brazo-a"]
    assert "Artículo superior: ausente" in no_parent.limitations
    assert "lluvia" not in no_parent.embedding_text
    ambiguous = contextualize([rows["brazo-a"], body, {**body, "id": "duplicado"}], 600)["brazo-a"]
    assert "Artículo superior: ambiguo" in ambiguous.limitations
    clipped = contextualize(collection, 1)["brazo-a"]
    assert clipped.embedding_text == literal.text and "presupuesto:Artículo superior" in clipped.limitations
    assert snapshot(fictional_db) == original_rows


def test_formato_preserva_cita_y_conserva_instrucciones(fictional_db):
    row = next(row for row in snapshot(fictional_db) if row["id"] == "brazo-a")
    text = "DOCENCIA\nPÁGINA 2\nDE 3\nAnota el código dos veces.\nPÁGINA 2"
    document = {**row, "texto": text, "articulo_tipo": "formato_seccion", "family_profile": "formato_institucional"}
    value = contextualize([document], 600)[row["id"]]
    assert value.text == text
    assert value.embedding_text.startswith("Anota el código dos veces.")
    assert "DOCENCIA" not in value.embedding_text and "limpieza" in value.sources


@pytest.mark.parametrize(("raw", "code", "status"), [
    ('{"outcome":"answered","answer":"Cuatro jornadas.","used_chunk_ids":["REF-1"],"unanswered_parts":["Horario sin respaldo."]}', None, "partial"),
    ('{"outcome":"out_of_scope","answer":"","used_chunk_ids":[],"unanswered_parts":[]}', None, "out_of_scope"),
    ('{"outcome":"insufficient_evidence","answer":"Sin respaldo.","used_chunk_ids":[],"unanswered_parts":[]}', "field_incoherence", "technical_error"),
    ('{"outcome":"answered","answer":"Texto","used_chunk_ids":["REF-1"]}', "schema_violation", "technical_error"),
    ('{"outcome":"answered","answer":"Texto","used_chunk_ids":["REF-99"],"unanswered_parts":[]}', "reference_outside_context", "technical_error"),
    ('{"outcome":"answered","answer":"Texto","used_chunk_ids":["fantasma"],"unanswered_parts":[]}', "reference_not_found", "technical_error"),
    ("texto inválido <think>razonamiento confidencial</think>", "invalid_json", "technical_error"),
])
def test_diagnostico_compacto_y_validacion(fictional_db, tmp_path, monkeypatch, raw, code, status):
    sent = []

    def fake_post(url, *, json, timeout):
        sent.append(json)
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "message": {"role": "assistant", "content": raw, "thinking": "razonamiento confidencial"},
            "done": True, "done_reason": "stop", "prompt_eval_count": 50,
            "eval_count": 10, "eval_duration": 500_000_000, "total_duration": 900_000_000,
            "load_duration": 100_000_000, "prompt_eval_duration": 200_000_000,
            "authorization": "secreto-portador",
        })

    monkeypatch.setattr("normativa.generation.providers.httpx.post", fake_post)
    config = Settings(SQLITE_PATH=str(fictional_db), LLM_PROVIDER="ollama", RAG_GENERATION_CONTRACT="compact",
                      RAG_TOKEN_ESTIMATION="bytes", ADMIN_API_KEY="secreto-configurado")
    result = diagnose(config, "¿Cuánto dura la custodia?", chunk_ids=["excepcion"], embedding_strategy=STRATEGY)
    diagnostics = result["generation"]
    assert len(sent) == 1 and diagnostics["request"] == sent[0]
    assert diagnostics["raw_content"] == diagnostics["provider_response"]["message"]["content"]
    assert diagnostics["ollama_metrics"]["total_duration"] == 900_000_000
    assert diagnostics["derived_metrics"]["output_tokens_per_second"] == 20
    assert result["backend_response"]["status"] == result["status"] == status
    assert result["indexed_inputs"]["excepcion"]["provenance"] == "reconstructed"
    assert result["context"][0]["text"] == result["indexed_inputs"]["excepcion"]["text"]
    assert diagnostics["validation"].get("code") == code
    assert diagnostics["validation"]["accepted"] == (code is None)
    if code != "invalid_json":
        assert diagnostics["declared_status"] == json.loads(raw)["outcome"]
        assert diagnostics["declared_references"] == json.loads(raw)["used_chunk_ids"]
    if status == "partial":
        assert result["citations"][0]["texto_fragmento"] == result["context"][0]["text"]
        assert "17 jornadas" in result["indexed_inputs"]["excepcion"]["embedding_text"]
    if status == "technical_error":
        assert not result["citations"] and result["abstention_reason"] is None
    output = tmp_path / "resultado.json"
    save_report(output, result)
    assert output.stat().st_mode & 0o777 == 0o600
    assert "razonamiento confidencial" not in output.read_text()
    assert "secreto-portador" not in output.read_text()
