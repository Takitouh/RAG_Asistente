import json
import sqlite3
from contextlib import closing

from normativa.corpus import db
from normativa.generation.citations import load_evidence
from normativa.generation.generator import NormativeGenerator
from normativa.retrieval.models import RetrievedChunk
from scripts.migrar_perfiles_documentales import audit, migrate, normalized_database
from test_corpus_management import mock_indexer, service, temp_db  # noqa: F401


def test_registration_copies_documentary_family_profile(service, monkeypatch, tmp_path):
    monkeypatch.setattr("normativa.corpus.service.settings.DATA_DIR", str(tmp_path))
    _, version = service.register_document(b"%PDF-test", "ensayo.pdf", "ensayo", "Ensayo", "fam_p_dc_28")
    assert version.perfil_procesamiento == "procedimiento_institucional"
    assert db.get_version(version.id, service.db_path).perfil_procesamiento == version.perfil_procesamiento


def test_migration_preserves_historical_rows_and_uses_verified_source_type(service, monkeypatch, tmp_path):
    monkeypatch.setattr("normativa.corpus.service.settings.DATA_DIR", str(tmp_path))
    registered = [service.register_document(f"%PDF-{v}".encode(), f"{v}.pdf", v, v, "fam_p_dc_28")[1]
                  for v in ("activa","historica")]
    path = service.db_path
    with closing(sqlite3.connect(path)) as conn, conn:
        for version in registered:
            conn.execute("""UPDATE versions SET perfil_procesamiento='reglamento_estructurado',
                is_active=?,report_json=? WHERE id=?""", (int(version.id=="activa"),
                    json.dumps({"profile_used":"procedimiento_institucional"}),version.id))
            conn.execute("""INSERT INTO chunks (id,version_id,document_id,document_name,articulo_tipo,
                categoria_id,family_id,page_start,page_end,texto,location_hint,created_at)
                VALUES (?,?,?,?,?,'cat_procedimientos','fam_p_dc_28',1,1,'Texto original','Actividad 1','2026')""",
                (version.id,version.id,version.document_id,"Ensayo","actividad_procedimiento"))
        plan = audit(conn)
        before = normalized_database(conn)
    candidates = [RetrievedChunk("activa","activa",0,{"articulo_tipo":"reglamento"},"falso","")]
    evidence = load_evidence(candidates, ["activa"], path)
    assert evidence[0].payload["perfil_procesamiento"] == "reglamento_estructurado"
    serialized = json.loads(NormativeGenerator._prompt("Consulta",evidence,set()))["evidencia"][0]
    assert serialized["tipo_fuente"] == "procedimiento" and serialized["texto"] == "Texto original"
    backup = tmp_path/"copia.sqlite"
    assert migrate(path,plan,backup) == ["activa"]
    assert migrate(path,plan,backup) == []
    with closing(sqlite3.connect(backup)) as conn:
        assert audit(conn) == plan
    with closing(sqlite3.connect(path)) as conn:
        assert normalized_database(conn) == before
        assert {v["id"]:v["decision"] for v in audit(conn)} == {"activa":"coincide","historica":"revision_manual"}
