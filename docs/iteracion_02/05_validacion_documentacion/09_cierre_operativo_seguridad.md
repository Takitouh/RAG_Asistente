# Lista de cierre operativo

Acciones manuales para una ventana autorizada. Ejecutarlas desde el host y proyecto existentes. El ensayo de Etapa 5A se limita a preparar esta lista. Usar el [manual de Etapa 4](../04_interfaz_seguridad_despliegue/05_despliegue_produccion.md) como referencia de inicio y detener únicamente procesos del proyecto identificado.

1. **Preparar el respaldo.** Reservar (con permisos de propietario) un directorio fuera de Git y guardar la configuración de encaminamiento anterior, sin publicar sus secretos. Pausar escrituras de aplicación. Crear una copia SQLite consistente mediante `sqlite3.Connection.backup` desde una conexión `file:data/db/normativa.db?mode=ro` con `uri=True`. Ejecutar `PRAGMA integrity_check` sobre la copia y guardar su SHA-256. Conservar también los PDFs registrados y sus rutas.
   Ejemplo de respaldo SQLite con el directorio `RESPALDO` ya creado como propietario.

   ```sh
   uv run --offline --no-sync python - "$RESPALDO/normativa.db" <<'PYTHON'
   import sqlite3
   import sys
   from contextlib import closing

   with closing(sqlite3.connect("file:data/db/normativa.db?mode=ro", uri=True)) as source:
       with closing(sqlite3.connect(sys.argv[1])) as copy:
           source.backup(copy)
           assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
   PYTHON
   sha256sum "$RESPALDO/normativa.db"
   ```
2. **Identificar el almacenamiento de Qdrant.** Desde el proyecto Compose vigente, obtener el ID con `docker compose ps -q qdrant`. Consultar el montaje con `docker inspect --format '{{range .Mounts}}{{if eq .Destination "/qdrant/storage"}}{{.Type}} {{.Name}} {{.Source}} {{.Destination}}{{end}}{{end}}' ID`. Confirmar montajes extras de WAL o snapshots si existen. Registrar proyecto, imagen y origen exacto del montaje.
3. **Respaldar y limitar el puerto.** Detener mediante `docker compose stop qdrant` en la ventana autorizada. Con las variables `QDRANT_SOURCE` y `RESPALDO` apuntando al origen confirmado y al directorio protegido, usar `sudo tar -C "$QDRANT_SOURCE" -czf "$RESPALDO/qdrant.tar.gz" .` y comprobar con `sudo tar -tzf "$RESPALDO/qdrant.tar.gz"`. Preservar el mismo volumen o bind mount al aplicar `127.0.0.1:6333:6333` y ejecutar `docker compose up -d --no-deps qdrant`. Evitar eliminar el servicio con volúmenes. Comprobar por inspección que el origen del montaje no cambió y por `ss -lnt` que el puerto escucha solo en loopback.
4. **Comprobar correspondencia.** Ejecutar `PYTHONPATH=. uv run --offline --no-sync python scripts/validate_qdrant_chunks.py` y `PYTHONPATH=. uv run --offline --no-sync python scripts/indexar_contextual.py --verify-only`. Comparar conteos y huellas con el respaldo. Si hay discrepancias, pausar la publicación y conservar el almacenamiento original.
5. **Rotar la clave.** Aplicar el procedimiento local del manual de Etapa 4 para generar y guardar la clave con permisos restrictivos y cargarla por entorno. El reinicio invalida sesiones anteriores. **La rotación también invalida las referencias opacas de los PDF generadas con la clave anterior**. Para volver a abrir una cita afectada, repetir la consulta con la aplicación disponible.
6. **Iniciar FastAPI.** Compilar con `npm run build` en `frontend`. Desde la raíz usar `APP_ENV=production`, `PUBLIC_ORIGIN` con el origen HTTPS exacto y la clave del entorno. Usar `uv run --offline --no-sync uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 32 --no-proxy-headers --no-server-header`, con el puerto acordado.
7. **Configurar el encaminamiento.** Una vez autorizada la publicación, apuntar el proxy o túnel al puerto loopback de FastAPI y revisar el certificado HTTPS y el dominio. Mantener Qdrant, Ollama, bases y archivos de configuración fuera de las rutas públicas.
8. **Comprobar HTTPS y permisos.** Verificar el certificado, `/health`, carga y recarga de la SPA, login y logout, 401 en `/api/admin/stats` sin sesión y 404 para `/.env`, `/src/main.tsx`, DB y sourcemaps.
9. **Verificar una consulta.** Usar un caso acordado de ensayo. Comparar el texto de la cita, el documento y su página física con el PDF abierto. Registrar estado y tiempo. Cotejar el resultado con la fuente antes de habilitar sesiones.
10. **Revertir si falla.** Cerrar o devolver la ruta del proxy a un destino previamente autorizado y seguro. Detener la instancia nueva y recuperar su predecesora con la misma garantía de permisos. Mantener Qdrant y Ollama privados. Si el montaje no coincide, detener Qdrant y volver a configurar el origen validado. Si se requiere restauración, preservar primero el estado fallido, recuperar SQLite y datos de Qdrant desde copias coherentes, comprobar integridad y correr ambos validadores antes de reabrir acceso. Mantener la clave rotada y actualizar el proceso autorizado que la consume.
