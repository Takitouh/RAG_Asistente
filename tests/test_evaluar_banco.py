import csv
import json
from pathlib import Path

import pytest

from normativa.config import Settings
from normativa.corpus import db
from scripts.diagnosticar_rag import diagnose
from scripts.evaluar_banco import HUMAN_FIELDS, evaluate, load_bank, local_endpoint, write_reports
from test_etapa3_rag import RecordingProvider, _response, synthetic  # noqa: F401


def test_csv_and_json_keep_exact_questions(tmp_path):
    rows = [{"id": "A1", "pregunta": "¿Cuánto dura el ensayo?\nSegunda línea."}]
    csv_path, json_path = tmp_path / "banco.csv", tmp_path / "banco.json"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, ["id", "pregunta"])
        writer.writeheader()
        writer.writerows(rows)
    json_path.write_text(json.dumps(rows))
    assert load_bank(csv_path, 1) == load_bank(json_path, 1) == rows
    with pytest.raises(ValueError, match="10 consultas"):
        load_bank(csv_path, 10)
    json_path.write_text(json.dumps([*rows, *rows]))
    with pytest.raises(ValueError, match="id único"):
        load_bank(json_path, 2)
    json_path.write_text(json.dumps([{**rows[0], "respuesta_esperada": "Privada"}]))
    with pytest.raises(ValueError, match="rúbrica separada"):
        load_bank(json_path, 1)


def test_diagnosis_and_exports_with_isolated_corpus(synthetic, tmp_path):
    database, retriever = synthetic
    config = Settings(SQLITE_PATH=str(database), QDRANT_COLLECTION="sintetico")
    provider = RecordingProvider(_response(["REF-1"], "La custodia dura diecisiete jornadas."))
    question = "¿Cuánto dura la custodia del prisma?"
    cases = [{"id": "A1", "pregunta": question}]

    def run(options, text):
        assert text == question
        return diagnose(options, text, retriever=retriever, provider=provider)

    rows = evaluate(config, cases, run)
    [row] = rows
    assert len(provider.requests) == 1
    assert row["estado"] == "complete"
    assert row["version_principal"] == "antigua"
    assert row["fragmentos_en_solicitud"] and row["fragmentos_recuperados"]
    assert row["respuesta_original"] and row["respuesta_final"]
    assert row["traza"] and row["tiempos_ms"]["total_ms"] > 0
    assert row["citas"][0]["version_id"] == "antigua"
    assert all(row[key] == "" for key in HUMAN_FIELDS)
    with db.get_connection(database) as conn:
        assert conn.execute("SELECT count(*) FROM traces").fetchone()[0] == 0
    output = tmp_path / "informe"
    write_reports(output, "directora", rows)
    assert json.loads((output / "resultados.json").read_text())["casos"] == rows
    with (output / "resultados.csv").open(encoding="utf-8-sig") as stream:
        csv_row = next(csv.DictReader(stream))
        assert json.loads(csv_row["citas"]) == row["citas"]
    with pytest.raises(FileExistsError):
        write_reports(output, "directora", rows)


def test_error_is_captured_without_stopping_bank():
    def unavailable(_config, _question):
        raise TimeoutError("detalle privado")

    rows = evaluate(Settings(), [
        {"id": "A", "pregunta": "Primera pregunta"},
        {"id": "B", "pregunta": "Segunda pregunta"},
    ], unavailable)
    assert [row["id"] for row in rows] == ["A", "B"]
    assert all(row["estado"] == "technical_error" and row["traza"] is None for row in rows)
    assert all(row["error_tecnico"]["tipo"] == "TimeoutError" for row in rows)
    assert "detalle privado" not in str(rows)


def test_formal_bank_stops_at_unpersisted_query():
    calls = []

    def unavailable(_config, question):
        calls.append(question)
        raise RuntimeError("No se pudo persistir la traza.")

    rows = evaluate(Settings(), [
        {"id": "A", "pregunta": "Primera pregunta"},
        {"id": "B", "pregunta": "Segunda pregunta"},
    ], unavailable, stop_on_provider_failure=True)
    assert calls == ["Primera pregunta"]
    assert rows[0]["estado"] == "technical_error"
    assert rows[0]["traza"] is None


def test_only_local_services_are_authorized():
    assert local_endpoint("http://localhost:11434", "ollama")
    assert local_endpoint("http://qdrant:6333", "qdrant")
    assert not local_endpoint("https://inferencia.example.invalid", "ollama")


@pytest.mark.parametrize(("name", "model"), [
    ("ollama", "qwen2.5:7b"), ("gemini", "gemini-3.1-flash-lite"),
])
def test_stable_profiles_use_same_question_without_rubric(name, model, monkeypatch, tmp_path, synthetic):
    import sqlite3
    from contextlib import closing

    import httpx

    from scripts import evaluar_banco

    database, retriever = synthetic
    bank_path = tmp_path / "banco.json"
    question = "¿Cuánto dura la custodia del prisma?"
    cases = [{"id": "A1", "pregunta": question}]
    bank_path.write_text(json.dumps(cases))
    rubric_path = tmp_path / "rubrica.json"

    with closing(db.get_connection(database)) as conn:
        reference = conn.execute("SELECT id, location_hint FROM chunks WHERE version_id='antigua'").fetchone()
    rubric_path.write_text(json.dumps([{
        "id": "A1", "respuesta_esperada": "Respuesta solo para el revisor",
        "referencias_esperadas": [{"version_id": "antigua", "chunk_id": reference["id"],
                                   "ubicacion": reference["location_hint"]}],
        "estados_aceptables": ["complete"], "criterios": ["Criterio solo para el revisor"],
        "justificacion_actualizacion": "Fixture sintético.",
    }]))
    config = Settings(SQLITE_PATH=str(database), QDRANT_COLLECTION="sintetico",
                      LLM_PROVIDER=name, LLM_MODEL=model, GOOGLE_API_KEY="clave-simulada-evaluacion")
    output = tmp_path / name
    private_preview = []

    def post(url, *, json=None, **_options):
        if url.endswith("/api/show"):
            return httpx.Response(200, json={"model_info": {}}, request=httpx.Request("POST", url))
        reply = _response(["REF-1"], "La custodia dura diecisiete jornadas.")
        assert "solo para el revisor" not in str(json)
        if name == "gemini":
            assert url.endswith(f"/{model}:generateContent")
            sent = json["contents"][0]["parts"][0]["text"]
            payload = {"modelVersion": model, "candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": reply}]},
            }], "usageMetadata": {"promptTokenCount": 240, "candidatesTokenCount": 24}}
        else:
            assert url.endswith("/api/chat")
            sent = json["messages"][-1]["content"]
            payload = {"model": model, "message": {"content": reply}, "done": True,
                       "done_reason": "stop", "prompt_eval_count": 240, "eval_count": 24}
        private_preview.append(sent)
        assert question in sent
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(evaluar_banco, "settings", config)
    monkeypatch.setitem(evaluar_banco.BANK_SIZES, "definitiva", 1)
    original_evaluate = evaluar_banco.evaluate

    def evaluate_isolated(snapshot_config, evaluation_cases, _run, **options):
        assert snapshot_config.SQLITE_PATH != str(database)
        assert evaluation_cases == cases
        snapshot = Path(snapshot_config.SQLITE_PATH)
        assert snapshot.parent.stat().st_mode & 0o777 == 0o700
        assert snapshot.stat().st_mode & 0o777 == 0o600
        assert Path(snapshot_config.DATA_DIR).parent == snapshot.parent
        rows = original_evaluate(
            snapshot_config, evaluation_cases,
            lambda config, text: diagnose(config, text, retriever=retriever, private_snapshot=snapshot),
            **options,
        )
        with closing(db.get_connection(snapshot)) as conn:
            trace = conn.execute("SELECT id, diagnostics_json FROM traces").fetchone()
            assert trace["id"] == rows[0]["traza"]
            assert len(json.loads(trace["diagnostics_json"])["generation"]["attempts"]) == 1
        return rows

    monkeypatch.setattr(evaluar_banco, "evaluate", evaluate_isolated)
    args = ["evaluar_banco", "definitiva", str(bank_path), "--rubrica", str(rubric_path),
            "--salida", str(output)]
    if name == "gemini":
        args.append("--autorizar-gemini")
    monkeypatch.setattr("sys.argv", args)
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    with closing(connection):
        before = connection.execute("SELECT count(*) FROM traces").fetchone()
        assert evaluar_banco.main() == 0
        assert connection.execute("SELECT count(*) FROM traces").fetchone() == before
    assert len(private_preview) == 1
    exported = json.loads((output / "resultados.json").read_text())
    row, = exported["casos"]
    assert row["proveedor"] == name and row["modelo_reportado"] == model
    assert row["respuesta_esperada"] == "Respuesta solo para el revisor"
    assert row["aceptado_por_contrato"] is True and row["dictamen_humano"] == ""
    assert row["fragmentos_recuperados"][0]["texto"]
    assert row["fragmentos_en_solicitud"] and row["entrega_confirmada"]
    assert len(exported["huellas"]["banco_sha256_canonico"]) == 64
    assert len(exported["huellas"]["rubrica_sha256_canonico"]) == 64
    assert "clave-simulada-evaluacion" not in str(exported)


def test_rejects_incompatible_provider_or_budget_and_gemini_without_authorization():
    from scripts.evaluar_banco import validate_profile

    gemini = Settings(LLM_PROVIDER="gemini", LLM_MODEL="gemini-3.1-flash-lite", GOOGLE_API_KEY="")
    with pytest.raises(ValueError, match="autorización explícita"):
        validate_profile(gemini, False)
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        validate_profile(gemini, True)
    with pytest.raises(ValueError, match="perfil estable"):
        validate_profile(Settings(LLM_PROVIDER="openrouter"), True)
    with pytest.raises(ValueError, match="presupuesto"):
        validate_profile(Settings(LLM_PROVIDER="ollama", LLM_MODEL="qwen2.5:7b", RAG_TOP_K=6), False)


def test_checkpoint_preserves_first_attempts_without_retry(monkeypatch):
    from scripts import evaluar_banco

    calls, waits, snapshots = [], [], []
    ticks = iter([0.0, 3.0, 15.0])
    monkeypatch.setattr(evaluar_banco, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(evaluar_banco, "sleep", waits.append)

    def unavailable(_config, question):
        calls.append(question)
        raise TimeoutError("detalle interno")

    cases = [{"id": "A", "pregunta": "Primera pregunta"}, {"id": "B", "pregunta": "Segunda pregunta"}]
    rows = evaluate(Settings(), cases, unavailable, interval_seconds=15,
                    checkpoint=lambda so_far: snapshots.append([row["id"] for row in so_far]))
    assert calls == [case["pregunta"] for case in cases]
    assert waits == [12.0]
    assert snapshots == [["A"], ["A", "B"]]
    assert all(row["estado"] == "technical_error" and row["inicio_utc"] for row in rows)
