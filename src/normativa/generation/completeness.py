"""Control de publicación para dependencias estructurales demostradas."""
from __future__ import annotations

import re

from normativa.generation.generator import GenerationResult, ResponseStatus, context_references, resolve_references
from normativa.retrieval.context_expander import structural_unit
from normativa.retrieval.explicit_matcher import match_explicit_reference
from normativa.retrieval.models import RetrievedChunk, StructuralGroup


def guard_completeness(
    query: str, response: GenerationResult, context: list[RetrievedChunk],
    groups: list[StructuralGroup], diagnostics: dict,
) -> GenerationResult:
    if not groups or response.abstained:
        return response
    reference = match_explicit_reference(query)
    selected = {chunk.chunk_id: chunk for chunk in context}
    covered = []
    blocked = []
    for group in groups:
        complete = not group.missing_roles and all(
            cid in selected and structural_unit(selected[cid]) == group.unit for cid in group.required_ids
        )
        if complete:
            covered.append(group)
        elif group.reason == "enumeration" or (
            group.reason in {"literal", "paragraph", "condition"} and reference is not None
            and reference.articulo_numero is not None
            and group.unit[1:3] == (reference.articulo_tipo, reference.articulo_numero)
        ):
            blocked.append(group)
    if not blocked:
        return response

    diagnostics["structural_gaps"] = [{
        "unit": group.unit, "reason": group.reason, "missing_roles": group.missing_roles,
        "missing_ids": [cid for cid in group.required_ids
                        if cid not in selected or structural_unit(selected[cid]) != group.unit],
    } for group in blocked]
    diagnostics["preliminary_status"] = response.status
    blocked_units = {group.unit for group in blocked}
    # Solo se conservan transcripciones íntegras de fragmentos citados que
    # pertenecen a otra unidad requerida. No se certifican paráfrasis.
    independent = {cid for group in covered if group.unit not in blocked_units
                   for cid in group.required_ids}
    quotes = {}
    for cid in response.used_chunk_ids:
        if cid in independent:
            text = " ".join(selected[cid].text.split())
            if text:
                quotes.setdefault(text, []).append(cid)

    paragraphs = []
    retained = set()
    for paragraph in re.split(r"\n\s*\n", response.answer):
        ids = quotes.get(" ".join(paragraph.split()))
        if ids and paragraph.strip() not in paragraphs:
            paragraphs.append(paragraph.strip())
            retained.update(ids)
    if not paragraphs:
        diagnostics["action"] = "abstain_on_structural_gap"
        return GenerationResult.insufficient(
            "Falta evidencia necesaria para responder y no se pudo verificar una parte independiente."
        )

    pending = list(dict.fromkeys(
        f"Queda pendiente la {('enumeración' if group.reason == 'enumeration' else 'disposición')} "
        f"solicitada del artículo {group.unit[2]}."
        if len(group.unit) >= 3 and isinstance(group.unit[2], int)
        else "Queda pendiente la unidad documental solicitada."
        for group in blocked
    ))
    revised = GenerationResult(
        status=ResponseStatus.PARTIAL, answer="\n\n".join(paragraphs), abstention_reason=None,
        unanswered_parts=pending,
        used_chunk_ids=[alias for alias, chunk in context_references(context).items()
                        if chunk.chunk_id in retained],
    )
    diagnostics["action"] = "keep_verifiable_partial"
    return resolve_references(revised, context, diagnostics)
