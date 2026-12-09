"""Endpoint público de consulta RAG."""
from __future__ import annotations

import logging
from math import ceil
import re
from datetime import datetime, timezone
from threading import BoundedSemaphore
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from normativa.api.documents import document_token, public_version
from normativa.config import settings
from normativa.corpus import db
from normativa.generation.conversation import MAX_HISTORY_MESSAGES, HistoryMessage
from normativa.generation.generator import ResponseStatus
from normativa.generation.rag_service import QueryStatus, RAGService, public_error_message
from normativa.tracing.db import insert_trace
from normativa.tracing.models import QueryTrace

query_router = APIRouter(prefix="/api", tags=["Consulta RAG"])


# ---------------------------------------------------------------------------
# Schemas Pydantic
# ---------------------------------------------------------------------------


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000, description="Pregunta en lenguaje natural")
    history: list[HistoryMessage] = Field(default_factory=list, max_length=MAX_HISTORY_MESSAGES)
    corpus_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @field_validator("history")
    @classmethod
    def check_turns(cls, history: list[HistoryMessage]) -> list[HistoryMessage]:
        roles = [message.role for message in history]
        if roles != ["user", "assistant"] * (len(roles) // 2):
            raise ValueError("El historial debe contener intercambios completos.")
        return history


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
    status: QueryStatus
    answer: str
    document_name: str | None
    citations: list[CitationOut]
    abstained: bool
    abstention_reason: str | None
    disclaimer: str
    latency_ms: float
    error_kind: str | None = None
    verification_status: str = "disabled"
    response_type: str = "normative"  # "greeting", "normative", "clarification", "abstention"
    clarification_needed: bool = False
    clarification_question: str | None = None
    answered_parts: list[str] = Field(default_factory=list)
    unanswered_parts: list[str] = Field(default_factory=list)
    corpus_fingerprint: str | None = None


# ---------------------------------------------------------------------------
# Dependencia del servicio
# ---------------------------------------------------------------------------


def get_rag_service() -> RAGService:
    return RAGService()


_slots = BoundedSemaphore(settings.MAX_CONCURRENT_QUERIES)
_ERROR_HTTP_STATUS = {"quota": 429, "timeout": 504}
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
        if request.history:
            result = service.query(question, history=request.history, history_fingerprint=request.corpus_fingerprint)
        else:
            result = service.query(question)
    except ValueError:
        raise HTTPException(status_code=422, detail="Escribe una pregunta de entre 3 y 1000 caracteres.") from None
    except RuntimeError:
        return JSONResponse(status_code=503, content={"status": "technical_error", "detail": public_error_message(None)})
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
    status_code = _ERROR_HTTP_STATUS.get(result.error_kind, 503)
    response = QueryResponse(
        status=result.status,
        error_kind=result.error_kind,
        answer=public_error_message(result.error_kind) if technical else public_text(result.answer, internal_ids) or "",
        document_name=public_text(result.document_name, internal_ids),
        citations=citations_out,
        abstained=result.abstained,
        abstention_reason=None if technical else public_text(result.abstention_reason, internal_ids),
        disclaimer=result.disclaimer,
        latency_ms=result.total_ms,
        response_type=result.response_type,
        verification_status=result.verification_status,
        clarification_needed=result.clarification_needed,
        clarification_question=public_text(result.clarification_question, internal_ids),
        answered_parts=[public_text(part, internal_ids) or "" for part in result.answered_parts],
        unanswered_parts=[public_text(part, internal_ids) or "" for part in result.unanswered_parts],
        corpus_fingerprint=result.corpus_fingerprint,
    )
    if technical:
        headers = {"Retry-After": str(ceil(result.retry_after))} if result.retry_after is not None else None
        return JSONResponse(status_code=status_code, headers=headers, content=response.model_dump(mode="json"))
    return response
