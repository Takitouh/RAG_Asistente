"""Proyección privada del JSON original que excluye texto libre e identificadores."""
from __future__ import annotations

import json
import re


def redact_model_output(raw: str) -> dict:
    try:
        original = json.loads(raw)
    except ValueError:
        return {"format": "invalid_json"}
    if not isinstance(original, dict):
        return {"format": "json_without_object"}

    fields = {}
    for field in ("status", "answer", "used_chunk_ids", "abstention_reason", "unanswered_parts"):
        if field not in original:
            continue
        value = original[field]
        if field == "status" and value in ("complete", "partial", "insufficient_evidence", "out_of_scope"):
            fields[field] = value
        elif value is None:
            fields[field] = None
        elif isinstance(value, str):
            fields[field] = "[texto omitido]" if value.strip() else ""
        elif isinstance(value, list):
            fields[field] = [
                element if field == "used_chunk_ids" and isinstance(element, str)
                and re.fullmatch(r"REF-[1-9][0-9]?", element) else "[valor omitido]"
                for element in value
            ]
        else:
            fields[field] = "[valor omitido]"
    return {"format": "json_object", "fields": fields, "extra_field_count": len(original) - len(fields)}
