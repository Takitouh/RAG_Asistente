# Consolidación de la expansión estructural

`main` incorpora la corrección S1 extraída de `c3002d8`. La clave de los formatos incluye documento, versión, tipo, ordinal y rango de páginas físicas. Así, un encabezado repetido en otra página queda fuera de la expansión automática. Un fragmento que atraviesa páginas conserva su rango y su texto. Los artículos conservan sus parágrafos y literales dentro de la versión autorizada. Los procedimientos mantienen los numerales multipágina y las actividades vecinas de un mismo subnumeral.

El recuperador, el selector de contexto y el generador ya consumían `structural_unit`. El cambio se aplicó en esa función compartida, que también determina la marca `unidad_incompleta` en la petición y en la traza. Se mantienen la recuperación híbrida, Qwen2.5:7b, BGE-M3 con los embeddings originales, el contrato `legacy` y los presupuestos de A. MMR continúa en la rama experimental.

## Arranque local para revisión

Ejecutar desde la raíz, con Ollama y Qdrant locales disponibles. Usar el frontend servido por FastAPI en `http://127.0.0.1:8000/`.

```sh
npm --prefix frontend run build
APP_ENV=development uv run --offline --no-sync uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

## Diagnóstico de una consulta

El diagnóstico utiliza la recuperación de la rama activa y guarda el resultado en un archivo local privado. Su traza se recoge en memoria durante el comando.

```sh
umask 077
install -d -m 700 data/diagnosticos/consolidacion_s1
printf 'Consulta: '
IFS= read -r consulta
PYTHONPATH=. .venv/bin/python scripts/diagnosticar_rag.py \
  --salida data/diagnosticos/consolidacion_s1/consulta.json rag "$consulta"
```

- `generation.request.messages` contiene el mensaje con la evidencia y el orden exactos presentados al modelo. `context` vincula los alias con fragmentos, versiones, páginas y marcas de incompletitud.
- `generation.declared_references` recoge los alias declarados en la salida, cuando se puede analizar. `citations` contiene las citas finales validadas.
- `generation.raw_content` conserva la salida recibida, con el filtrado de secretos y razonamiento interno del diagnóstico existente. `response` es la respuesta final.
- `generation.validation` y `error` registran el resultado del contrato y el motivo del fallo. Cuando la consulta no llama a Ollama, los campos de solicitud y salida pueden estar ausentes.

## Banco complementario

`tests/fixtures/expansion_estructural/` contiene cinco preguntas, 12 fragmentos ficticios y cuatro versiones de tres documentos. `preguntas.json` contiene solo el identificador y el texto de la consulta. `corpus.json` conserva las páginas físicas, los metadatos de las unidades, los encabezados repetidos y una versión histórica distractora. `evidencias.json` fija por adelantado la respuesta, el estado y los identificadores de evidencia y distractores.

Para una futura prueba, cargar `corpus.json` en una SQLite temporal y una colección Qdrant aislada mediante las herramientas de ensayo existentes. Usar los IDs declarados en el corpus para que los resultados puedan cotejarse con el banco. Enviar únicamente las preguntas al recuperador y al modelo, y evaluar después con `evidencias.json`. Comprobar qué fragmentos se recuperaron, cuáles llegaron al modelo y cuáles respaldan la respuesta. En el caso de varias fuentes se necesita evidencia para cada parte. En el caso parcial se debe conservar el dato respaldado y declarar ausente el teléfono. El banco quedó preparado para ejecución futura.

## Verificación

| Comprobación | Resultado |
|---|---|
| Pytest completo con Ollama, corpus SQLite de ensayo y conteos Qdrant | 265 aprobadas, 1 fallida, 0 omitidas, 1 advertencia; 147,93 s |
| Pruebas de expansión estructural | 3 aprobadas |
| Vitest | 27 aprobadas en 4 archivos, 0 fallidas y 0 omitidas |
| Build de producción | TypeScript y Vite completaron el build |
| FastAPI en loopback con SQLite temporal | `/health` y `/` devolvieron HTTP 200, con el frontend compilado |
| Validador original | 565 puntos, correspondencia biunívoca, 0 discrepancias |
| Validador contextual | 565 puntos íntegros, 0 pendientes |
| CLI de diagnóstico | Verificada con una fuente sintética y un proveedor de prueba, en aceptación y rechazo |
| Banco complementario | 5 casos, 12 fragmentos y 4 versiones. Referencias, rangos de páginas y versiones autorizadas comprobados |

El único fallo final de pytest fue `test_calidad_generativa_real_ollama[premisa]`. Ollama corrigió los datos de la premisa y devolvió `partial` por un pendiente improcedente. Se esperaba `complete`. La repetición focalizada en una copia de `444c7f0` reprodujo el mismo estado y pendiente. No hubo pruebas omitidas en la ejecución final.

El replay de solo lectura con las cinco semillas archivadas reprodujo el orden exacto de S1. F-DC-128 aportó 4 de los 5 fragmentos finales, frente a 13 de 14 en la ejecución original. El cotejo usó los IDs archivados, sin volver a enviar la consulta institucional.

Las huellas inicial y final fueron idénticas byte por byte. Se preservaron **565 fragmentos, 384 activos, 13 versiones, 12 activas, 74 artículos del Reglamento de 2021 y 271 trazas**. Ambas colecciones conservaron 565 puntos y sus SHA-256. Los logs y huellas se guardaron localmente en `data/diagnosticos/consolidacion_s1/`.

Desde la raíz se usaron estos comandos de verificación. Para la suite completa, `copia_sqlite` apunta a un respaldo temporal poblado de SQLite y Qdrant permanece disponible para la regresión que consulta conteos. La integración real con Ollama usa un corpus ficticio en SQLite temporal y Qdrant en memoria.

```sh
SQLITE_PATH="$copia_sqlite" RUN_OLLAMA_INTEGRATION=1 .venv/bin/python -m pytest -q -ra
npm --prefix frontend test
npm --prefix frontend run build
PYTHONPATH=. .venv/bin/python scripts/validate_qdrant_chunks.py
PYTHONPATH=. .venv/bin/python scripts/indexar_contextual.py --verify-only
```
