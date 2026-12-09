"""Orquesta recuperación, generación y trazabilidad de la consulta."""
from __future__ import annotations

import json
import logging
import sqlite3
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from typing import Literal

from normativa.config import settings
from normativa.corpus.db import get_active_versions, get_connection
from normativa.corpus.models import NormativeVersion, ProcessingStatus
from normativa.generation.citations import Citation, build_citations, load_evidence
from normativa.generation.completeness import guard_completeness
from normativa.generation.conversation import (
    CLARIFICATION, CLARIFICATION_QUESTION, ContextDecision, HistoryMessage, configured_provider, contextualize,
    corpus_fingerprint,
)
from normativa.generation.generator import _DISCLAIMER, GenerationResult, NormativeGenerator, ResponseStatus, context_references
from normativa.generation.intents import is_greeting_or_social
from normativa.generation.providers import GenerationError, GenerationTimeout, LLMProvider
from normativa.retrieval.context_expander import structural_unit
from normativa.retrieval.models import RetrievedChunk
from normativa.retrieval.retriever import NormativeRetriever
from normativa.tracing.db import insert_trace
from normativa.tracing.models import QueryTrace, elapsed

_MAX_QUERY_LEN = 1000
_MIN_QUERY_LEN = 3
_STRUCTURAL_FAILURES = {"invalid_json", "schema_violation", "field_incoherence", "natural_status", "natural_body"}
_RETRY_DELAY = 0.25
_MIN_RETRY_WINDOW = 1.0
_UNAVAILABLE = "El asistente no está disponible en este momento. Vuelve a enviar tu pregunta en unos instantes."
_PUBLIC_ERRORS = {
    "invalid_response": "No pude generar una respuesta confiable en este momento. Intenta nuevamente o reformula tu pregunta.",
    "provider_unavailable": _UNAVAILABLE,
    "quota": _UNAVAILABLE,
    "timeout": _UNAVAILABLE,
    "corpus_changed": "La documentación disponible cambió durante la consulta. Vuelve a enviar la pregunta.",
}
_TECHNICAL_ERROR = "No pude completar la consulta en este momento. Intenta nuevamente."
logger = logging.getLogger(__name__)


def public_error_message(kind: str | None) -> str:
    return _PUBLIC_ERRORS.get(kind, _TECHNICAL_ERROR) if kind else _TECHNICAL_ERROR


def _remaining(deadline: float) -> float:
    remaining = deadline - time.perf_counter()
    if remaining <= 0:
        raise GenerationTimeout("Se agotó el presupuesto de la consulta.", code="timeout")
    return remaining


QueryStatus = ResponseStatus | Literal["clarification"]


@dataclass
class RAGResponse:
    answer: str = ""
    version_id: str | None = None
    document_name: str | None = None
    citations: list[Citation] = field(default_factory=list)
    status: QueryStatus = ResponseStatus.INSUFFICIENT
    abstention_reason: str | None = None
    error_kind: str | None = None
    retry_after: float | None = None
    disclaimer: str = _DISCLAIMER
    trace_id: str = ""
    retrieval_ms: float = 0.0
    generation_ms: float = 0.0
    total_ms: float = 0.0
    verification_status: str = "disabled"
    response_type: str = "abstention"
    clarification_question: str | None = None
    authorized_versions: list[str] = field(default_factory=list)
    answered_parts: list[str] = field(default_factory=list)
    unanswered_parts: list[str] = field(default_factory=list)
    corpus_fingerprint: str | None = None

    @property
    def abstained(self) -> bool:
        return self.status in {ResponseStatus.INSUFFICIENT, ResponseStatus.OUT_OF_SCOPE}

    @property
    def clarification_needed(self) -> bool:
        return bool(self.clarification_question)


def _trace_chunk(chunk: RetrievedChunk) -> dict:
    return {
        "chunk_id": chunk.chunk_id, "version_id": chunk.version_id, "score": chunk.score,
        "location": chunk.location_hint, "origin": chunk.payload.get("origin"),
    }


def authorized_versions(db_path: str | Path | None) -> list[NormativeVersion]:
    return [
        version for version in get_active_versions(db_path)
        if not version.inconsistencia_identidad and version.status == ProcessingStatus.PROCESADO
        and version.estado_revision == "APROBADO"
    ]


class RAGService:
    def __init__(
        self,
        retriever: NormativeRetriever | None = None,
        generator: NormativeGenerator | None = None,
        db_path: str | Path | None = None,
        provider: LLMProvider | None = None,
        trace_sink: Callable[[QueryTrace], None] | None = None,
        *, retry_generation: bool = True,
    ) -> None:
        if generator is not None and provider is not None:
            raise ValueError("Inyecte el generador o el proveedor, según corresponda.")
        self._retriever = retriever or NormativeRetriever(db_path=db_path, collection_name=settings.rag_collection)
        self._generator = generator or NormativeGenerator(provider=provider)
        if getattr(self._generator, "capture_redacted_response", False) is True and trace_sink is None:
            raise ValueError("La captura privada requiere un receptor de trazas separado.")
        self._db_path = db_path
        self._trace_sink = trace_sink
        self._max_generation_attempts = 2 if retry_generation else 1

    def _registered_reference_ids(self, ids: set[str]) -> set[str]:
        """Comprueba solo identidad para un rechazo, sin leer evidencia de otras versiones."""
        placeholders = ",".join("?" for _ in ids)
        with closing(get_connection(self._db_path)) as conn:
            return {row["id"] for row in conn.execute(
                f"""SELECT c.id FROM chunks c
                    WHERE c.version_id IN (SELECT v.id FROM versions v)
                    AND c.id IN ({placeholders})""", sorted(ids),
            )}

    def _check_corpus(self, fingerprint: str | None) -> None:
        if corpus_fingerprint(authorized_versions(self._db_path)) != fingerprint:
            raise GenerationError("Cambió el corpus autorizado.", code="corpus_changed")

    def _generate_with_retry(
        self, query: str, context: list[RetrievedChunk], incomplete_units: set[tuple],
        fingerprint: str | None, deadline: float, timings: dict, diagnostics: dict,
    ) -> tuple[GenerationResult, list[Citation]]:
        attempts: list[dict] = []
        diagnostics["attempts"] = attempts
        previous_metrics: dict = {}
        for number in range(1, self._max_generation_attempts + 1):
            self._check_corpus(fingerprint)
            timeout = _remaining(deadline)
            started = time.perf_counter()
            metrics: dict = {}
            attempt = {"number": number, "outcome": "error"}
            attempts.append(attempt)
            try:
                generated = self._generator.generate(
                    query, context, timings, metrics, incomplete_units=incomplete_units,
                    registered_references=self._registered_reference_ids, timeout=timeout,
                )
                with elapsed(timings, "validation_ms"):
                    citations = build_citations(context, generated.used_chunk_ids)
                    if len(citations) != len(generated.used_chunk_ids):
                        raise GenerationError("No se pudieron resolver todas las citas.", code="reference_resolution")
                _remaining(deadline)
                self._check_corpus(fingerprint)
                attempt.update(outcome="validated", status=generated.status)
                return generated, citations
            except Exception as exc:
                code = exc.code if isinstance(exc, GenerationError) else "internal_error"
                attempt["code"] = code
                if isinstance(exc, GenerationError) and exc.violations:
                    attempt["violations"] = exc.violations
                if number == self._max_generation_attempts or not isinstance(exc, GenerationError):
                    raise
                if code not in _STRUCTURAL_FAILURES and not exc.transient:
                    raise
                delay = exc.retry_after if exc.retry_after is not None else _RETRY_DELAY
                if deadline - time.perf_counter() < delay + _MIN_RETRY_WINDOW:
                    diagnostics["retry_skipped"] = "insufficient_time"
                    if exc.retry_after is not None:
                        raise
                    raise GenerationTimeout("Saldo insuficiente para reintentar.", code="timeout") from None
                diagnostics["retry_wait_ms"] = delay * 1000
            finally:
                attempt["elapsed_ms"] = (time.perf_counter() - started) * 1000
                for key in ("provider_http_status", "provider_failure_type", "input_tokens", "output_tokens"):
                    if key in metrics:
                        attempt[key] = metrics[key]
                if "raw_content" in metrics:
                    attempt["raw_content"] = metrics["raw_content"]
                for key in previous_metrics:
                    diagnostics.pop(key, None)
                diagnostics.update(metrics)
                previous_metrics = metrics
            if delay:
                time.sleep(delay)
        raise AssertionError("Se agotaron los intentos sin resultado")

    def query(
        self, query_text: str, *, history: list[HistoryMessage] | None = None,
        history_fingerprint: str | None = None,
    ) -> RAGResponse:
        start = time.perf_counter()
        deadline = start + settings.RAG_QUERY_TIMEOUT_SECONDS
        query_text = query_text.strip()
        if not _MIN_QUERY_LEN <= len(query_text) <= _MAX_QUERY_LEN:
            raise ValueError(f"La consulta debe tener entre {_MIN_QUERY_LEN} y {_MAX_QUERY_LEN} caracteres.")

        result = RAGResponse(trace_id=str(uuid.uuid4()), verification_status=(
            "not_applicable" if self._generator.verification_enabled is True else "disabled"
        ))
        timings = dict.fromkeys(
            ("embedding_ms", "semantic_ms", "lexical_ms", "selection_ms", "generation_ms", "validation_ms",
             "verification_ms", "verification_validation_ms"), 0.0,
        )
        versions: list[NormativeVersion] = []
        candidates: list[RetrievedChunk] = []
        context: list[RetrievedChunk] = []
        incomplete_units: set[tuple] = set()
        retrieval_diagnostics: dict = {}
        generation_diagnostics: dict = {}
        conversation_diagnostics = {"action": "original", "history_state": "absent", "messages_used": 0, "calls": 0}
        verification_diagnostics = {"enabled": self._generator.verification_enabled is True, "state": "not_run"}
        stage_diagnostics = generation_diagnostics
        provider_name = model_name = error = error_type = social_type = None
        execution_status = "ok"
        retrieval_query = query_text
        clarify = False
        try:
            versions = authorized_versions(self._db_path)
            result.corpus_fingerprint = corpus_fingerprint(versions)
            social, message, social_type = is_greeting_or_social(query_text, versions[0].nombre if versions else None)
            if versions and not social:
                compatible = result.corpus_fingerprint == history_fingerprint
                if history:
                    conversation_diagnostics["history_state"] = "compatible" if compatible else "discarded"
                stage_diagnostics = conversation_diagnostics
                with elapsed(timings, "contextualization_ms"):
                    decision = contextualize(
                        query_text, history if compatible and history else (),
                        lambda: configured_provider(settings, lambda: self._generator.provider),
                        conversation_diagnostics,
                        allow_rewrite=settings.conversational_profile_allowed, timeout=_remaining(deadline),
                    )
                    if conversation_diagnostics["calls"]:
                        # Evita aplicar una reformulación del corpus anterior si hubo una activación durante la llamada.
                        versions = authorized_versions(self._db_path)
                        current_fingerprint = corpus_fingerprint(versions)
                        if current_fingerprint != result.corpus_fingerprint:
                            conversation_diagnostics["history_state"] = "changed_during_contextualization"
                            if decision.action == "rewrite":
                                decision = ContextDecision(action="clarify", standalone_query=None,
                                                           clarification=CLARIFICATION_QUESTION)
                        result.corpus_fingerprint = current_fingerprint
                _remaining(deadline)
                stage_diagnostics = generation_diagnostics
                conversation_diagnostics["action"] = decision.action
                clarify = decision.action == "clarify"
                if decision.action == "rewrite" and decision.standalone_query is not None:
                    retrieval_query = decision.standalone_query
            result.authorized_versions = [v.id for v in versions]
            if versions:
                result.version_id, result.document_name = versions[0].id, versions[0].nombre
            if social and message:
                result.answer = message
                result.status = ResponseStatus.SOCIAL
                result.response_type = "greeting"
                execution_status = "social"
            elif clarify:
                result.status = "clarification"
                result.response_type = "clarification"
                result.document_name = None
                result.answer = result.clarification_question = CLARIFICATION
            else:
                stage_diagnostics = retrieval_diagnostics
                _remaining(deadline)
                with elapsed(timings, "retrieval_ms"):
                    retrieval = self._retriever.retrieve(retrieval_query, result.authorized_versions, timings=timings)
                result.version_id, result.document_name = retrieval.version_id, retrieval.document_name
                candidates = retrieval.candidates
                seed_ids = {chunk.chunk_id for chunk in retrieval.seeds}
                _remaining(deadline)
                retrieval_diagnostics.update({
                    "rankings": {
                        name: [_trace_chunk(chunk) for chunk in ranking]
                        for name, ranking in retrieval.rankings.items()
                    },
                    "initial_chunks": [chunk.chunk_id for chunk in retrieval.seeds],
                    "expanded_chunks": [chunk.chunk_id for chunk in retrieval.chunks if chunk.chunk_id not in seed_ids],
                    "omitted_by_expansion": [chunk.chunk_id for chunk in retrieval.omitted_expansion],
                    "outside_initial_limit": [chunk.chunk_id for chunk in candidates if chunk.chunk_id not in seed_ids],
                })
                with elapsed(timings, "selection_ms"):
                    evidence = load_evidence(retrieval.chunks, result.authorized_versions, self._db_path)
                    groups = retrieval.structural_groups
                    selection = self._generator.select_context(
                        retrieval_query, evidence, structural_groups=tuple(groups),
                        seed_ids=tuple(chunk.chunk_id for chunk in retrieval.seeds),
                    ) if evidence or groups else None
                    if selection is not None:
                        retrieval_diagnostics.update(
                            omitted_by_count=selection.omitted_by_count,
                            omitted_by_budget=selection.omitted_by_budget,
                            omitted_as_duplicate=selection.omitted_as_duplicate,
                        )
                    verified_ids = {chunk.chunk_id for chunk in evidence}
                    retrieval_diagnostics["unverified_chunks"] = [
                        chunk.chunk_id for chunk in retrieval.chunks if chunk.chunk_id not in verified_ids
                    ]
                    if groups or retrieval.structural_search:
                        ranked_ids = {chunk.chunk_id for chunk in candidates}
                        expanded_ids = {chunk.chunk_id for chunk in retrieval.chunks}
                        selected_ids = {chunk.chunk_id for chunk in selection.chunks} if selection is not None else set()
                        retrieval_diagnostics["structural_search"] = retrieval.structural_search
                        retrieval_diagnostics["structural_groups"] = [{
                            "unit": group.unit, "reason": group.reason, "required": group.required_ids,
                            "missing_roles": group.missing_roles,
                            "outside_candidates": [cid for cid in group.required_ids if cid not in ranked_ids],
                            "missing_after_expansion": [cid for cid in group.required_ids if cid not in expanded_ids],
                            "missing_after_authorization": [cid for cid in group.required_ids
                                                            if cid in expanded_ids and cid not in verified_ids],
                            "withheld_during_selection": [cid for cid in group.required_ids
                                                          if cid in verified_ids and cid not in selected_ids],
                        } for group in groups]
                if selection is not None and selection.chunks:
                    provider = self._generator.provider
                    provider_name, model_name = provider.provider_name, provider.model_name
                    context = selection.chunks
                    incomplete_units = selection.incomplete_units | {
                        structural_unit(chunk) for chunk in retrieval.omitted_expansion
                    }
                    stage_diagnostics = generation_diagnostics
                    generated, result.citations = self._generate_with_retry(
                        retrieval_query, context, incomplete_units, result.corpus_fingerprint,
                        deadline, timings, generation_diagnostics,
                    )
                    completeness: dict = {}
                    guarded = guard_completeness(retrieval_query, generated, context, groups, completeness)
                    if guarded is not generated:
                        result.citations = build_citations(context, guarded.used_chunk_ids)
                        generated = guarded
                        generation_diagnostics["completeness"] = completeness
                    verification_diagnostics["preliminary_status"] = generated.status
                    verification_diagnostics["skip_reason"] = ("disabled" if not verification_diagnostics["enabled"]
                                                               else "status_not_complete" if generated.status != ResponseStatus.COMPLETE
                                                               else None)
                    result.verification_status = "not_applicable" if verification_diagnostics["enabled"] else "disabled"
                    if verification_diagnostics["enabled"] and generated.status == ResponseStatus.COMPLETE:
                        preliminary = generated
                        preliminary_citations = result.citations
                        try:
                            stage_diagnostics = verification_diagnostics
                            verification_diagnostics["state"] = "error"
                            if _remaining(deadline) < _MIN_RETRY_WINDOW:
                                raise GenerationError("Tiempo insuficiente para verificar.", code="verification_time")
                            generated = self._generator.verify(
                                retrieval_query, context, generated, timings, verification_diagnostics, incomplete_units,
                                timeout=_remaining(deadline), original_query=query_text,
                            )
                            with elapsed(timings, "verification_validation_ms"):
                                result.citations = build_citations(context, generated.used_chunk_ids)
                                if len(result.citations) != len(generated.used_chunk_ids):
                                    raise GenerationError("No se pudieron resolver las citas finales.", code="reference_resolution")
                            _remaining(deadline)
                            self._check_corpus(result.corpus_fingerprint)
                        except GenerationError as exc:
                            recoverable = {"provider_unavailable", "provider_communication", "timeout", "quota",
                                           "invalid_json", "field_incoherence", "schema_violation", "token_budget", "verification_time",
                                           "provider_protocol", "incomplete_generation"}
                            if exc.code not in recoverable:
                                raise
                            _remaining(deadline)
                            self._check_corpus(result.corpus_fingerprint)
                            generated, result.citations = preliminary, preliminary_citations
                            result.verification_status = "unavailable"
                            verification_diagnostics.update(state="unavailable", error_code=exc.code,
                                                            preliminary_preserved=True,
                                                            validation={"accepted": False, "code": exc.code})
                        else:
                            result.verification_status = ("verified" if verification_diagnostics.get("decision") == "keep"
                                                          else "corrected")
                            verification_diagnostics.update(state="validated", preliminary_preserved=False)
                    result.status = generated.status
                    result.response_type = generated.response_type
                    result.abstention_reason = generated.abstention_reason
                    result.answer = generated.public_answer or "No hay una respuesta sustentada para esta consulta."
                    result.unanswered_parts = generated.unanswered_parts
                else:
                    result.abstention_reason = (
                        retrieval.abstention_reason or "No hay fragmentos verificables dentro del presupuesto de contexto."
                    )
                    result.answer = "No hay evidencia suficiente para responder la consulta."
                _remaining(deadline)
                if result.abstained:
                    execution_status = "abstained"
        except Exception as exc:
            execution_status = "error"
            error_type = type(exc).__name__
            if isinstance(exc, GenerationError) and exc.retry_after is not None and isfinite(exc.retry_after):
                result.retry_after = exc.retry_after
            if stage_diagnostics is conversation_diagnostics:
                code = exc.code if isinstance(exc, GenerationError) else "internal_error"
                conversation_diagnostics.update(action="error", error_code=code)
                error = "No se pudo contextualizar la consulta."
                result.error_kind = {
                    "timeout": "timeout", "quota": "quota", "contextualization_invalid": "invalid_response",
                    "incomplete_generation": "invalid_response", "provider_protocol": "invalid_response",
                    "provider_communication": "provider_unavailable", "provider_unavailable": "provider_unavailable",
                }.get(code)
            elif isinstance(exc, GenerationError):
                error = str(exc)
                classification = "generation"
                if exc.code in _STRUCTURAL_FAILURES:
                    classification = "structural_validation"
                elif exc.code.startswith("reference_"):
                    classification = "reference_validation"
                if (classification in {"structural_validation", "reference_validation"}
                        or exc.code in {"incomplete_generation", "provider_protocol"}):
                    result.error_kind = "invalid_response"
                elif exc.code in {"provider_communication", "provider_unavailable"}:
                    result.error_kind = "provider_unavailable"
                elif exc.code in {"quota", "timeout", "corpus_changed"}:
                    result.error_kind = exc.code
                stage_diagnostics["validation"] = {
                    "accepted": False, "classification": classification, "code": exc.code, "reason": error,
                    **({"violations": exc.violations} if exc.violations else {}),
                }
            else:
                stage = ("verificación" if stage_diagnostics is verification_diagnostics else
                         "generación o citación" if context else "recuperación o selección")
                error = f"Error interno en {stage}."
                if stage_diagnostics is retrieval_diagnostics:
                    stage_diagnostics["stage"] = (
                        "selection" if "rankings" in retrieval_diagnostics else
                        "lexical" if timings["lexical_ms"] else
                        "qdrant" if timings["semantic_ms"] else
                        "embedding" if timings["embedding_ms"] else "retrieval"
                    )
                stage_diagnostics["validation"] = {
                    "accepted": False, "classification": "internal", "code": "internal_error", "reason": error,
                }
            result.status = ResponseStatus.TECHNICAL_ERROR
            result.response_type = "error"
            result.answer = public_error_message(result.error_kind)
            result.abstention_reason = None
            result.citations = []
            result.answered_parts = []
            result.unanswered_parts = []

        result.total_ms = (time.perf_counter() - start) * 1000
        result.retrieval_ms = timings.get("retrieval_ms", 0.0)
        result.generation_ms = timings["generation_ms"]
        collection_name = getattr(self._retriever, "collection_name", None)
        trace = QueryTrace(
            id=result.trace_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            query=query_text,
            version_id=result.version_id,
            retrieved_chunks_json=json.dumps([_trace_chunk(c) for c in candidates]),
            response=result.answer,
            citations_json=json.dumps([c.to_dict() for c in result.citations]),
            abstained=result.abstained,
            abstention_reason=result.abstention_reason,
            retrieval_ms=result.retrieval_ms,
            generation_ms=result.generation_ms,
            total_ms=result.total_ms,
            execution_status=execution_status,
            error_message=error,
            query_type=(social_type or "greeting") if execution_status == "social" else str(result.status),
            context_chunks_json=json.dumps([
                {**_trace_chunk(chunk), "reference": alias, "text": chunk.text,
                 "document_name": chunk.payload.get("document_name"),
                 "document_profile": chunk.payload.get("perfil_procesamiento"), "literal": chunk.payload.get("inciso_marker"),
                 "incomplete_unit": structural_unit(chunk) in incomplete_units}
                for alias, chunk in context_references(context).items()
            ]),
            authorized_versions_json=json.dumps([
                {"id": v.id, "family_id": v.family_id, "nombre": v.nombre, "document_id": v.document_id}
                for v in versions
            ]),
            diagnostics_json=json.dumps({
                "provider": provider_name, "model": model_name, "status": result.status,
                "error_kind": result.error_kind, "budget_ms": settings.RAG_QUERY_TIMEOUT_SECONDS * 1000,
                "retrieval": retrieval_diagnostics, "generation": generation_diagnostics,
                "contextualization": conversation_diagnostics,
                "verification": {**verification_diagnostics, "public_status": result.verification_status,
                                 "final_status": result.status},
                "timings_ms": {**timings, "total_ms": result.total_ms}, "error_type": error_type,
                "collection": collection_name if isinstance(collection_name, str) else None,
            }),
        )
        try:
            if self._trace_sink is None:
                insert_trace(trace, db_path=self._db_path)
            else:
                self._trace_sink(trace)
        except (sqlite3.Error, OSError) as exc:
            logger.error(
                "Error persistiendo consulta %s (%s), resultado previo=%s, intentos=%s, latencia_ms=%.1f",
                result.trace_id, type(exc).__name__, result.status,
                generation_diagnostics.get("attempts", []), result.total_ms,
            )
            return RAGResponse(
                trace_id=result.trace_id, status=ResponseStatus.TECHNICAL_ERROR,
                response_type="error", error_kind="persistence",
                answer=public_error_message("persistence"), total_ms=result.total_ms,
            )
        return result
