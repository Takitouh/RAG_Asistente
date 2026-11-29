"""Formato natural experimental y resolución determinista de sus referencias."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, cast

from normativa.generation.providers import GenerationError
from normativa.retrieval.models import RetrievedChunk

NaturalStatus = Literal["complete", "partial", "insufficient_evidence", "out_of_scope"]

FORMAT_PROMPT = """\
Responde en texto natural, sin JSON ni pasos de razonamiento.
En la primera línea escribe solo uno de estos estados, sin comillas ni formato Markdown:
complete si resuelves todos los puntos, partial si respondes al menos uno y queda otro sin respaldo,
insufficient_evidence si la consulta pertenece al ámbito pero ningún punto tiene respaldo,
out_of_scope si la consulta es ajena al ámbito, aunque se hayan recuperado fragmentos.
En las líneas siguientes escribe la respuesta. Coloca cada referencia junto a su afirmación con
la forma [REF-1], usando exclusivamente los alias de la evidencia. Si usas varias, pon cada una
en sus propios corchetes. En partial termina con una línea «Sin respaldo:» seguida de los puntos
originales que siguen pendientes. Solo partial lleva esa línea y sus pendientes no llevan citas.
En insufficient_evidence y out_of_scope escribe solamente el motivo breve, sin citas ni hechos normativos.
"""

_STATES = {"complete", "partial", "insufficient_evidence", "out_of_scope"}
_PENDING = "Sin respaldo:"
_PENDING_MARKER = re.compile(r"\bSin respaldo\s*:", re.I)
_MARKER = re.compile(r"(?<![\\\[])\[(REF-[1-9][0-9]*)\](?!\])")
_ALIAS_LIKE = re.compile(r"\bREF(?:\b|(?=[_0-9]))", re.I)
_STATE_LINE = re.compile(
    r"(?im)^[ \t>*#_\x60-]*(?:estado[ \t]*[:=]|"
    r"(?:complete|partial|insufficient_evidence|out_of_scope|technical_error)[ \t*_\x60]*$)",
)
_UNEXPECTED = re.compile(
    r"(?i)<\s*[a-z/!?]|&(?:lt|#60|#x3c);|[\u0000-\u0008\u000b-\u001f\u007f\u202a-\u202e\u2066-\u2069]"
    r"|\[\d+\]|\b(?:used_chunk_ids|unanswered_parts|abstention_reason|unidad_incompleta)\b|\x60{3}",
)


@dataclass(frozen=True)
class NaturalAnswer:
    status: NaturalStatus
    answer: str
    chunk_ids: list[str]
    pending: list[str]
    reason: str | None = None


def parse_natural_cited(raw: str, references: dict[str, RetrievedChunk], metrics: dict) -> NaturalAnswer:
    """Conserva el texto y enumera únicamente los chunks citados y autorizados."""
    header, _, body = raw.replace("\r\n", "\n").strip().partition("\n")
    status_line = header.strip()
    metrics["declared_status"] = status_line if status_line in _STATES else None
    if status_line not in _STATES:
        raise GenerationError("Falta un estado inicial permitido.", code="natural_status")
    body = body.strip()
    if not body or _STATE_LINE.search(body) or _UNEXPECTED.search(body):
        raise GenerationError("El cuerpo está vacío o contiene formato inesperado.", code="natural_body")

    status = cast(NaturalStatus, status_line)
    lines = body.splitlines()
    pending_markers = _PENDING_MARKER.findall(body)
    pending = []
    if status == "partial":
        if len(pending_markers) != 1 or not lines[-1].startswith(_PENDING):
            raise GenerationError("Una parcial requiere una sola línea final Sin respaldo.", code="field_incoherence")
        missing = lines[-1].removeprefix(_PENDING).strip()
        if not any(ch.isalnum() for ch in missing) or _ALIAS_LIKE.search(missing):
            raise GenerationError("El pendiente debe tener texto y carecer de referencias.", code="field_incoherence")
        pending = [missing]
        body = "\n".join(lines[:-1]).strip()
    elif pending_markers:
        raise GenerationError("Solo una parcial admite la línea Sin respaldo.", code="field_incoherence")

    aliases = _MARKER.findall(body)
    metrics["extracted_references"] = aliases
    if _ALIAS_LIKE.search(_MARKER.sub("", body)):
        raise GenerationError("Hay un alias ajeno a la sintaxis [REF-n].", code="reference_syntax")
    if any(alias not in references for alias in aliases):
        raise GenerationError("Hay referencias fuera del contexto autorizado.", code="reference_outside_context")
    if status in {"insufficient_evidence", "out_of_scope"}:
        if aliases or not any(ch.isalnum() for ch in body):
            raise GenerationError("La abstención requiere un motivo sin citas.", code="field_incoherence")
        return NaturalAnswer(status, "", [], [], body)
    if not aliases or not any(ch.isalnum() for ch in _MARKER.sub("", body)):
        raise GenerationError("La respuesta requiere texto y referencias.", code="field_incoherence")

    # Se enumera por identidad original. Cada aparición retiene su posición en la prosa.
    order = dict.fromkeys(references[alias].chunk_id for alias in aliases)
    numbers = {cid: index for index, cid in enumerate(order, 1)}
    rendered = _MARKER.sub(lambda match: f"[{numbers[references[match[1]].chunk_id]}]", body)
    return NaturalAnswer(status, rendered, list(order), pending)
