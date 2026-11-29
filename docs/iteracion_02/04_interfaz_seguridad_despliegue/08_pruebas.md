# Pruebas e integridad

| Comprobación ejecutada | Resultado |
| --- | --- |
| `.venv/bin/python -m pytest -q` | **252 aprobadas, 7 omitidas por flag**, en 37,67 s. Usó copia SQLite poblada, PDFs temporales y Qdrant 1.19.2 aislado en loopback con 565 puntos copiados. |
| `RUN_OLLAMA_INTEGRATION=1 .venv/bin/python -m pytest -q tests/test_etapa3_rag.py -k generacion_real_ollama` | **1 aprobada**, 19 fuera de selección, 21,46 s. Se ejecutó con SQLite temporal y Qdrant en memoria. |
| `npm test` en `frontend/` | **27 aprobadas** en 4 archivos. |
| `npm run build` en `frontend/` | TypeScript y Vite terminaron con código 0. JS y CSS compilados, sin sourcemaps. |
| `.venv/bin/python scripts/validate_qdrant_chunks.py` | 565 fragmentos SQLite y 565 puntos en la colección original, cero discrepancias. |
| `.venv/bin/python scripts/indexar_contextual.py --verify-only` | 565 puntos experimentales verificados, cero pendientes. |
| FastAPI con React y TLS local | Recarga SPA, rutas sensibles 404, administración anónima 401, login y revocación, consulta completa y cinco citas cotejadas. |
| Chrome local | Aviso inicial y ancho comprobados a 360, 390, 768 y 1440 px. Reemplazo de borrador, Enter de consulta, expansión por teclado, login, recarga, panel móvil y cierre. |
| `docker compose config -q` en ambos perfiles | Ambos válidos. El perfil de producción sin clave se rechazó. |
| Arranque FastAPI sin clave y exclusiones Git | Producción sin clave rechazada. Se comprobaron las reglas de archivos de entorno y el build sin claves de la comprobación. |
| `git diff --check` | Código 0. |

Se actualizó el contrato esperado por las regresiones de API pública para comprobar que los identificadores dejan de enviarse y que la traza los conserva. El primer intento completo, con Qdrant inaccesible deliberadamente, registró siete fallos: seis por expectativas del contrato anterior y uno en la prueba de conteos al faltar un servicio. Se revisaron las expectativas HTTP afectadas y se ejecutó la suite completa, incluida la prueba de conteos, en una instancia con el binario Qdrant local y datos temporales. Las pruebas anteriores de calidad generativa se conservaron. El ensayo puntual de Ollama verifica integración. La observación 3 mantiene los resultados fallidos de pruebas de calidad anteriores.

Los registros de `evidencias/` muestran resultados y tiempos reales. En los anchos estrechos de Chrome el panel usa un menú de navegación móvil. La captura del panel muestra 261 trazas por las consultas de ensayo en la copia. La base original sigue con 259. Las huellas completas de SQLite, IDs, textos, metadatos y vectores de ambas colecciones coinciden antes y después. También coinciden los 565 fragmentos, los 384 activos, las 13 versiones, las 12 activas y los 74 artículos del RTG 2021. La base conserva integridad y sus claves foráneas.

## Repetición

1. Crear una copia SQLite consistente mediante `sqlite3.Connection.backup` desde una conexión al corpus en modo de solo lectura. Apuntar `SQLITE_PATH` a la copia y `DATA_DIR` al directorio temporal de PDFs. Configurar `QDRANT_URL` con una instancia temporal, en loopback, y cargar allí una copia de los puntos originales para la prueba de correspondencia. Mantener el corpus real fuera del entorno de la suite.
2. Ejecutar los comandos de la tabla con `PYTHONPATH=.` desde la raíz del repositorio. Los dos validadores se ejecutan por separado sobre el corpus real en modo de lectura.
3. Generar el build e iniciar la instancia de ensayo según el [manual de producción](05_despliegue_produccion.md). Revisar las rutas y los controles visuales de [accesibilidad](07_accesibilidad_responsive.md) con los cuatro anchos indicados.

## Archivos nuevos y paquete

- Nueve informes de esta carpeta, sus capturas y registros en `evidencias/`, y el ZIP de revisión.
- `src/normativa/api/security.py` y `src/normativa/api/documents.py`.
- `frontend/src/components/chat/AnswerMarkdown.tsx`.
- `tests/conftest.py` y `tests/test_etapa4_http.py`.

El ZIP incluye la matriz académica y una copia revisable de los archivos modificados y nuevos de esta etapa, con un manifiesto SHA-256. Conserva las rutas de los informes desde la raíz del repositorio. Las referencias de la matriz a informes de etapas anteriores se siguen en el repositorio.
