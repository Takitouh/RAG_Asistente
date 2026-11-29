import csv
import json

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


def test_only_local_services_are_authorized():
    assert local_endpoint("http://localhost:11434", "ollama")
    assert local_endpoint("http://qdrant:6333", "qdrant")
    assert not local_endpoint("https://inferencia.example.invalid", "ollama")
