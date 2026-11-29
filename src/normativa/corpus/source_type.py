"""Clasificación de fuente a partir de los tipos estructurales persistidos."""

_SOURCE_TYPES = {
    "acuerdo": "reglamento",
    "cierre": "reglamento",
    "preambulo": "reglamento",
    "reglamento": "reglamento",
    "actividad_procedimiento": "procedimiento",
    "seccion_procedimiento": "procedimiento",
    "formato_instruccion": "formato",
    "formato_seccion": "formato",
    "documento_general": "documento_general",
}


def source_type(chunk_type: str | None) -> str | None:
    return _SOURCE_TYPES.get(chunk_type)
