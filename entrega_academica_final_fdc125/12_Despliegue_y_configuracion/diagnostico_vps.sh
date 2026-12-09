#!/usr/bin/env bash
# Diagnóstico de solo lectura. Ejecutar en el VPS, desde el proyecto Compose efectivo.
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  printf 'Uso: bash %s ARCHIVO_COMPOSE [PROYECTO_COMPOSE]\n' "$0" >&2
  exit 2
fi
compose=(docker compose -f "$1")
if [[ $# -eq 2 ]]; then compose+=(-p "$2"); fi

"${compose[@]}" ps --format 'table {{.Service}}\t{{.Image}}\t{{.State}}\t{{.Health}}'
for service in app qdrant ollama; do
  id=$("${compose[@]}" ps -q "$service")
  if [[ -z "$id" ]]; then
    printf 'Servicio %s sin contenedor en ejecución\n' "$service"
    continue
  fi
  printf '\n[%s]\n' "$service"
  docker inspect --format 'Referencia={{.Config.Image}} ID={{.Image}} estado={{.State.Status}} salud={{if .State.Health}}{{.State.Health.Status}}{{else}}sin-healthcheck{{end}}' "$id"
  docker image inspect --format 'Revisión OCI={{with index .Config.Labels "org.opencontainers.image.revision"}}{{.}}{{else}}sin-etiqueta{{end}}' "$(docker inspect --format '{{.Image}}' "$id")"
  docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination .RW}}{{end}}' "$id"
done

if [[ -n "$("${compose[@]}" ps -q app)" ]]; then
  "${compose[@]}" exec -T app python - <<'PY'
import json
import re
import sqlite3
from pathlib import Path
from urllib.request import urlopen
from normativa.config import settings

fields = ("LLM_PROVIDER", "LLM_MODEL", "EMBED_MODEL", "APP_ENV", "QDRANT_COLLECTION",
          "RAG_GENERATION_CONTRACT", "RAG_VERIFICATION_ENABLED", "CONTEXTUALIZATION_ENABLED",
          "CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY")
for key in fields:
    value = str(getattr(settings, key))
    # Los nombres de proveedor, modelo y colección son identificadores, sin URL ni consulta.
    print(f"{key}={value}" if re.fullmatch(r"[A-Za-z0-9_./:-]{1,120}", value)
          and "://" not in value else f"{key}=valor-atípico-omitido")

for name, url in (
    ("FastAPI", "http://127.0.0.1:8000/health"),
    ("Qdrant", settings.QDRANT_URL.rstrip("/") + "/readyz"),
    ("Ollama", settings.OLLAMA_BASE_URL.rstrip("/") + "/api/version"),
):
    try:
        with urlopen(url, timeout=4) as response:
            print(f"{name} HTTP={response.status}")
    except Exception as exc:
        print(f"{name} verificación={type(exc).__name__}")

try:
    db = Path(settings.SQLITE_PATH).resolve(strict=True)
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=4) as conn:
        conn.execute("PRAGMA query_only=ON")
        items = conn.execute("""
            SELECT f.codigo, v.id, count(ch.id)
            FROM versions v
            LEFT JOIN families f ON v.family_id = f.id
            LEFT JOIN categories c ON f.categoria_id = c.id
            LEFT JOIN chunks ch ON ch.version_id = v.id
            WHERE v.is_active = 1 AND v.status = 'PROCESADO'
                AND v.estado_revision = 'APROBADO' AND v.inconsistencia_identidad = 0
                AND (f.estado IS NULL OR f.estado = 'ACTIVO')
                AND (c.estado IS NULL OR c.estado = 'ACTIVO')
            GROUP BY f.codigo, v.id ORDER BY f.codigo,v.id
        """).fetchall()
        print(f"Versiones documentales autorizables={len(items)}")
        for codigo, version, fragmentos in items:
            print(json.dumps({"familia": codigo, "version_id": version, "fragmentos": fragmentos},
                             ensure_ascii=False))
except (OSError, sqlite3.Error) as exc:
    print(f"Inventario SQLite no disponible: {type(exc).__name__}")
PY
fi
if [[ -n "$("${compose[@]}" ps -q ollama)" ]]; then
  "${compose[@]}" exec -T ollama ollama list
fi
