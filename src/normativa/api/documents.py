"""Presentación institucional y entrega controlada de PDFs."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from normativa.config import settings
from normativa.corpus import db
from normativa.corpus.models import NormativeVersion, ProcessingStatus
from normativa.generation.rag_service import authorized_versions

documents_router = APIRouter(prefix="/api/documents", tags=["Documentos"])
_development_key = secrets.token_bytes(32)


def public_version(version: NormativeVersion, db_path: str | Path | None = None) -> dict:
    family = db.get_family(version.family_id, db_path)
    return {
        "nombre": version.nombre,
        "codigo": family.codigo if family else None,
        "tipo": family.categoria_nombre if family else version.categoria_nombre,
        "version_institucional": version.numero_version_institucional or (
            str(version.anio) if version.anio else None
        ),
        "acuerdo": version.numero_acuerdo,
    }


def document_token(version: NormativeVersion) -> str:
    key = settings.ADMIN_API_KEY.encode() or _development_key
    identity = f"pdf:{version.id}:{version.document_id}".encode()
    return hmac.digest(key, identity, "sha256").hex()


def approved_document_pdf(
    version: NormativeVersion | None, db_path: str | Path | None = None,
) -> FileResponse:
    missing = HTTPException(404, "El PDF solicitado no está disponible.")
    if (
        version is None or version.status != ProcessingStatus.PROCESADO
        or version.estado_revision != "APROBADO" or version.inconsistencia_identidad
    ):
        raise missing
    doc = db.get_document(version.document_id, db_path)
    if doc is None or not doc.file_path:
        raise missing
    try:
        path = Path(doc.file_path).resolve()
        root = (Path(settings.DATA_DIR) / "pdfs").resolve()
        if not path.is_relative_to(root) or path.suffix.lower() != ".pdf" or not path.is_file():
            raise missing
        with path.open("rb") as stream:
            if stream.read(5) != b"%PDF-":
                raise missing
            stream.seek(0)
            if not hmac.compare_digest(hashlib.file_digest(stream, "sha256").hexdigest(), doc.file_hash):
                raise missing
    except (OSError, ValueError, RuntimeError):
        raise missing from None
    return FileResponse(
        path, media_type="application/pdf", filename=doc.filename,
        content_disposition_type="inline", headers={"Cache-Control": "private, no-store"},
    )


@documents_router.get("/{token}")
def get_public_pdf(token: str) -> FileResponse:
    if len(token) == 64 and all(c in "0123456789abcdef" for c in token):
        for version in authorized_versions(None):
            if hmac.compare_digest(document_token(version), token):
                return approved_document_pdf(version)
    raise HTTPException(404, "El PDF solicitado no está disponible.")
