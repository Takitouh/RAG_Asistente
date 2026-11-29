from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from normativa.api import query, security
from normativa.api.documents import document_token
from normativa.api.main import app
from normativa.config import settings
from normativa.corpus import db
from normativa.corpus.models import DocumentMetadata, NormativeVersion, ProcessingStatus
from normativa.generation.citations import Citation
from normativa.generation.generator import ResponseStatus
from normativa.generation.rag_service import RAGResponse


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    database = tmp_path / "corpus.db"
    monkeypatch.setattr(settings, "SQLITE_PATH", str(database))
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path / "data"))
    api = TestClient(app, base_url="https://normativa.test")
    with api:
        yield api


def register(id_: str, family: str, active: bool = True, review: str = "APROBADO", mismatch: bool = False,
             outside: Path | None = None):
    path = outside or Path(settings.DATA_DIR) / "pdfs" / f"{id_}.pdf"
    content = f"%PDF-1.7\n% {id_}\n".encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    db.save_document(DocumentMetadata(f"document_{id_}", path.name, str(path),
                                      sha256(content).hexdigest(), len(content), "2026-01-01"))
    version = NormativeVersion(
        id_, f"document_{id_}", f"Documento {family}", "01-026" if family == "fam_reglamento_tg" else None,
        2021, None, None, ProcessingStatus.PROCESADO, None, active, "2026-01-01", "2026-01-01",
        family_id=family, numero_version_institucional="03", estado_revision=review,
        inconsistencia_identidad=mismatch,
    )
    db.save_version(version)
    return version, content


@pytest.mark.parametrize(("code", "location", "end"), [
    ("RTG", "Capítulo I, Artículo 12, Parágrafo 1, Literal b)", 3),
    ("P-DC-28", "Actividad 4, numeral 4.2", 4),
    ("F-DC-124", "Sección 2. Modalidad", 3),
])
def test_public_citation_metadata_and_document(isolated, code, location, end):
    family = next(f for f in db.list_families() if f.codigo == code)
    version, pdf = register("internal_version", family.id)
    evidence = "Texto original íntegro.\nSegundo renglón."
    citation = Citation("internal_chunk", version.id, version.document_id, "Nombre interno", 1, "I",
                        None, 12, None, "1", "b)", 3, end, location, evidence)
    result = RAGResponse(trace_id="internal_trace", status=ResponseStatus.COMPLETE,
                         answer="Consulta sustentada.", version_id=version.id, citations=[citation])
    app.dependency_overrides[query.get_rag_service] = lambda: SimpleNamespace(query=lambda _: result)
    try:
        result = isolated.post("/api/query", json={"query": "Consulta de prueba"}).json()
    finally:
        app.dependency_overrides.pop(query.get_rag_service)
    assert not {"trace_id", "version_id", "authorized_versions"} & result.keys()
    c = result["citations"][0]
    assert {"chunk_id", "document_id", "version_id"}.isdisjoint(c)
    assert [c["codigo"], c["tipo"], c["version_institucional"]] == [code, family.categoria_nombre, "03"]
    assert (c["location_hint"], c["page_start"], c["page_end"], c["texto_fragmento"]) == (location, 3, end, evidence)
    path, page = c["pdf_url"].split("#")
    assert page == "page=3"
    response = isolated.get(path)
    assert response.content == pdf and response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert isolated.get(path, headers={"Range": "bytes=0-4"}).content == b"%PDF-"


def test_pdf_rechecks_current_authority_and_file_identity(isolated, tmp_path):
    historic, _ = register("historical_version", "fam_reglamento_tg", active=False)
    pending, _ = register("pending_version", "fam_reglamento_tg", active=False, review="PENDIENTE")
    discrepancy, _ = register("identity_discrepancy", "fam_reglamento_tg", mismatch=True)
    external, _ = register("outside_directory", "fam_p_dc_28", outside=tmp_path / "elsewhere.pdf")
    changed, _ = register("changed_contents", "fam_f_dc_124")
    Path(db.get_document(changed.document_id).file_path).write_bytes(b"%PDF-1.7 different contents")
    admin = {"X-Admin-Key": settings.ADMIN_API_KEY}
    assert isolated.get(f"/api/admin/versions/{historic.id}/pdf").status_code == 401
    assert isolated.get(f"/api/admin/versions/{historic.id}/pdf", headers=admin).status_code == 200
    for item in (historic, pending, discrepancy, external, changed):
        assert isolated.get(f"/api/documents/{document_token(item)}").status_code == 404
    for item in (pending, discrepancy, external, changed):
        assert isolated.get(f"/api/admin/versions/{item.id}/pdf", headers=admin).status_code == 404
    assert isolated.get("/api/documents/" + "0" * 64).status_code == 404
    public = isolated.get("/api/versions/active").json()
    assert all("id" not in source for source in public["active_corpus"])


def test_prod_session_origin_expiry_and_logout(isolated, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "PUBLIC_ORIGIN", "https://normativa.test")
    now = [10_000.0]
    monkeypatch.setattr(security, "time", SimpleNamespace(monotonic=lambda: now[0]))
    credentials = {"admin_key": settings.ADMIN_API_KEY}
    foreign = {"Origin": "https://elsewhere.invalid"}
    same = {"Origin": settings.PUBLIC_ORIGIN}
    assert isolated.post("/api/admin/login", headers=foreign, json=credentials).status_code == 403
    r = isolated.post("/api/admin/login", headers=same, json=credentials)
    assert r.status_code == 200
    assert "Secure" in r.headers["Set-Cookie"]
    assert set(r.json()) == {"success", "message"}
    cookie = r.cookies["admin_session"]
    assert cookie != settings.ADMIN_API_KEY
    assert isolated.post("/api/admin/logout", headers=foreign).status_code == 403
    assert isolated.get("/api/admin/me").status_code == 200
    now[0] += settings.ADMIN_SESSION_SECONDS + 1
    assert isolated.get("/api/admin/me").status_code == 401
    r = isolated.post("/api/admin/login", headers=same, json=credentials)
    cookie = r.cookies["admin_session"]
    assert isolated.post("/api/admin/logout", headers=same).status_code == 200
    isolated.cookies.set("admin_session", cookie)
    assert isolated.get("/api/admin/me").status_code == 401


def test_notes_private_and_saturated_queries_traced(isolated, monkeypatch):
    result = RAGResponse(trace_id="internal_trace", answer="Detalle privado", status=ResponseStatus.TECHNICAL_ERROR)
    app.dependency_overrides[query.get_rag_service] = lambda: SimpleNamespace(query=lambda _: result)
    try:
        response = isolated.post("/api/query", json={"query": "Consulta válida"})
        assert response.status_code == 503
        assert "Detalle privado" not in response.text and "internal_trace" not in response.text
        slots = SimpleNamespace(acquire=lambda **kwargs: False)
        monkeypatch.setattr(query, "_slots", slots)
        response = isolated.post("/api/query", json={"query": "Consulta en saturación"})
        assert response.status_code == 503 and response.json()["status"] == "unavailable"
        with db.get_connection() as conn:
            assert conn.execute("SELECT count(*) FROM traces WHERE query_type='unavailable'").fetchone()[0] == 1
    finally:
        app.dependency_overrides.pop(query.get_rag_service)


def test_public_assets_and_body_limits(isolated, monkeypatch, tmp_path):
    from normativa.api import main
    (tmp_path / "assets").mkdir()
    for name in ("index.html", ".env", "assets/index-demo.js", "assets/index-demo.js.map"):
        (tmp_path / name).write_text("contenido de prueba")
    monkeypatch.setattr(main, "_FRONTEND_DIR", tmp_path)
    for route in ("/", "/admin", "/admin/login", "/assets/index-demo.js"):
        assert isolated.get(route).status_code == 200
    for route in ("/.env", "/src/main.tsx", "/assets/index-demo.js.map", "/api/desconocido"):
        assert isolated.get(route).status_code == 404
    assert isolated.post("/api/query", content=b"x" * 17000).status_code == 413
    assert isolated.post("/api/query", content=iter([b" " * 17000])).status_code == 413
    missing = isolated.get("/api/admin/stats")
    assert missing.status_code == 401 and missing.headers["Cache-Control"] == "no-store"
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "")
    with pytest.raises(RuntimeError, match="ADMIN_API_KEY"):
        security.validate_production()
