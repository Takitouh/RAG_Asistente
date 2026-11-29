"""Endpoint público de consulta RAG."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from threading import BoundedSemaphore
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from normativa.api.documents import document_token, public_version
from normativa.config import settings
from normativa.corpus import db
from normativa.generation.generator import ResponseStatus
from normativa.generation.rag_service import RAGService
from normativa.tracing.db import insert_trace
from normativa.tracing.models import QueryTrace

query_router = APIRouter(prefix="/api", tags=["Consulta RAG"])


# ---------------------------------------------------------------------------
# Schemas Pydantic
# ---------------------------------------------------------------------------


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000, description="Pregunta en lenguaje natural")


class CitationOut(BaseModel):
    document_name: str
    codigo: str | None = None
    tipo: str | None = None
    version_institucional: str | None = None
    acuerdo: str | None = None
    pdf_url: str | None = None
    capitulo_numero: int | None = None
    capitulo_romano: str | None = None
    capitulo_titulo: str | None = None
    articulo_numero: int | None = None
    articulo_ordinal: str | None = None
    paragrafo_numero: str | None = None
    inciso_marker: str | None = None
    page_start: int
    page_end: int
    location_hint: str
    texto_fragmento: str


class QueryResponse(BaseModel):
    status: ResponseStatus
    answer: str
    document_name: str | None
    citations: list[CitationOut]
    abstained: bool
    abstention_reason: str | None
    disclaimer: str
    latency_ms: float
    error_kind: str | None = None
    response_type: str = "normative"  # "greeting", "normative", "clarification", "abstention"
    clarification_needed: bool = False
    clarification_question: str | None = None
    answered_parts: list[str] = Field(default_factory=list)
    unanswered_parts: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Dependencia del servicio
# ---------------------------------------------------------------------------


def get_rag_service() -> RAGService:
    return RAGService()


_slots = BoundedSemaphore(settings.MAX_CONCURRENT_QUERIES)
_TECHNICAL_ERROR = "No pudimos completar la consulta."
_GENERATION_ERRORS = {
    "invalid_response": (503, "El asistente no pudo validar la respuesta generada."),
    "provider_unavailable": (503, "El proveedor de generación está temporalmente indisponible."),
    "quota": (429, "El proveedor alcanzó su límite de uso o cuota."),
    "timeout": (504, "El proveedor agotó el tiempo de espera."),
}
_INTERNAL = re.compile(
    r"\b(?:REF-\d+|used_chunk_ids|abstention_reason|answered_parts|unanswered_parts|"
    r"clarification_question|trace_id|version_id|chunk_id|EVIDENCIA_USADA)\b", re.I,
)


def public_text(text: str | None, internal_ids: set[str]) -> str | None:
    if text is None:
        return None
    text = _INTERNAL.sub("", text)
    for identifier in sorted(internal_ids, key=len, reverse=True):
        text = re.sub(rf"(?<![\w-]){re.escape(identifier)}(?![\w-])", "", text)
    return text


@query_router.post("/query", response_model=QueryResponse, responses={
    429: {"model": QueryResponse}, 503: {"model": QueryResponse}, 504: {"model": QueryResponse},
})
def query_normativa(
    request: QueryRequest,
    service: RAGService = Depends(get_rag_service),
) -> QueryResponse | JSONResponse:
    question = request.query.strip()
    if len(question) < 3:
        raise HTTPException(422, "Escribe una pregunta de entre 3 y 1000 caracteres.")
    if not _slots.acquire(blocking=False):
        try:
            insert_trace(QueryTrace(
                id=str(uuid4()), created_at=datetime.now(timezone.utc).isoformat(), query=question,
                version_id=None, retrieved_chunks_json="[]", response="", citations_json="[]",
                abstained=False, abstention_reason=None, retrieval_ms=0, generation_ms=0, total_ms=0,
                execution_status="error", query_type="unavailable", error_message="Capacidad de consultas agotada.",
            ), db_path=getattr(service, "_db_path", None))
        except Exception:
            logging.getLogger(__name__).warning("No se pudo registrar la solicitud por saturación.")
        return JSONResponse(
            status_code=503, headers={"Retry-After": "5"},
            content={"status": "unavailable", "detail": "El asistente está ocupado. Intenta en unos segundos."},
        )
    try:
        result = service.query(question)
    except ValueError:
        raise HTTPException(status_code=422, detail="Escribe una pregunta de entre 3 y 1000 caracteres.") from None
    except RuntimeError:
        return JSONResponse(status_code=503, content={"status": "technical_error", "detail": _TECHNICAL_ERROR})
    finally:
        _slots.release()

    versions = {}
    source_path = getattr(service, "_db_path", None)
    internal_ids = {
        value for value in [result.trace_id, result.version_id, *result.authorized_versions]
        if value and len(value) >= 4
    }
    citations_out = []
    for citation in result.citations:
        internal_ids.update(value for value in (citation.chunk_id, citation.document_id, citation.version_id) if len(value) >= 4)
        if citation.version_id not in versions:
            versions[citation.version_id] = db.get_version(citation.version_id, source_path)
        version = versions[citation.version_id]
        fields = citation.to_dict()
        fields["document_name"] = version.nombre if version else public_text(citation.document_name, internal_ids)
        if version and version.document_id == citation.document_id and citation.page_start > 0:
            fields.update(public_version(version, source_path))
            fields["pdf_url"] = f"/api/documents/{document_token(version)}#page={citation.page_start}"
        fields["document_name"] = fields["document_name"] or "Documento institucional"
        citations_out.append(CitationOut(**fields))

    technical = result.status == ResponseStatus.TECHNICAL_ERROR
    status_code, error_message = _GENERATION_ERRORS.get(result.error_kind, (503, _TECHNICAL_ERROR))
    response = QueryResponse(
        status=result.status,
        error_kind=result.error_kind,
        answer=error_message if technical else public_text(result.answer, internal_ids) or "",
        document_name=public_text(result.document_name, internal_ids),
        citations=citations_out,
        abstained=result.abstained,
        abstention_reason=None if technical else public_text(result.abstention_reason, internal_ids),
        disclaimer=result.disclaimer,
        latency_ms=result.total_ms,
        response_type=result.response_type,
        clarification_needed=result.clarification_needed,
        clarification_question=public_text(result.clarification_question, internal_ids),
        answered_parts=[public_text(part, internal_ids) or "" for part in result.answered_parts],
        unanswered_parts=[public_text(part, internal_ids) or "" for part in result.unanswered_parts],
    )
    if technical:
        return JSONResponse(status_code=status_code, content=response.model_dump(mode="json"))
    return response
