# Corrección de identidad documental y metadatos generativos

Rama `fix/documentary-metadata`, basada en `main` en `5b5a5c2`. El generador estable conserva el contrato original, el modelo, las instrucciones de sistema y sus presupuestos. La corrección se limita al registro documental y a la etiqueta de fuente dentro de la evidencia.

## Diagnóstico de las trece versiones

El registro de versiones validaba la familia y copiaba su categoría, pero omitía `perfil_procesamiento` al construir `NormativeVersion`. El modelo y SQLite daban por defecto `reglamento_estructurado`. Para procesar, el servicio sí consultaba el perfil de familia, de modo que el reporte `profile_used` y los tipos de fragmento reflejan el procesamiento correcto. El registro ahora copia explícitamente el perfil de la familia.

Las familias y categorías se comprobaron contra el reporte de procesamiento y los tipos de fragmentos de cada versión. La auditoría completa contiene los IDs de familia y categorías tanto de familia como de fragmentos.

| Versión | Fragmentos | Familia y categoría comprobadas | Perfil antes → después |
|---|---:|---|---|
| Reglamento 2019, histórico | 181 | Reglamento · cat_reglamentos | reglamento_estructurado |
| Reglamento 2021 | 210 | Reglamento · cat_reglamentos | reglamento_estructurado |
| F-AM-04 v18 | 1 | F-AM-04 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-124 v2 | 12 | F-DC-124 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-125 v2 | 48 | F-DC-125 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-126 v2 | 3 | F-DC-126 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-127 v2 | 11 | F-DC-127 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-128 v2 | 28 | F-DC-128 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-129 v2 | 3 | F-DC-129 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-130 v4 | 1 | F-DC-130 · cat_formatos | reglamento_estructurado → formato_institucional |
| F-DC-196 v2 | 3 | F-DC-196 · cat_formatos | reglamento_estructurado → formato_institucional |
| P-DC-28 v3 | 39 | P-DC-28 · cat_procedimientos | reglamento_estructurado → procedimiento_institucional |
| P-DC-29 v3 | 25 | P-DC-29 · cat_procedimientos | reglamento_estructurado → procedimiento_institucional |

El perfil identifica el procesador y la categoría agrupa documentos. `tipo_fuente` expresa la naturaleza documental a partir del tipo estructural del fragmento verificado en SQLite. Un procedimiento se presenta como `procedimiento`, un formato como `formato` y un reglamento como `reglamento`. Los tipos generales o desconocidos usan la etiqueta neutra `documento_general`. La resolución de evidencia sigue comprobando identidad y versión antes de construir el contexto. Los alias, texto y orden conservan su representación anterior.

## Migración e integridad

El diagnóstico abrió la base en solo lectura. La migración requiere un plan explícito que coincida con el diagnóstico actual. Corrige solo discrepancias en versiones activas con familia y categoría coherentes en todos los chunks y confirmación del procesador en `profile_used`. Las discrepancias históricas o insuficientemente corroboradas quedan para revisión manual. El Reglamento de 2019 conservó todos sus datos.

El ensayo sobre una copia aplicó 11 correcciones y cero en la repetición. En la base local, la migración obtuvo un bloqueo de escritura, creó una copia de seguridad con SQLite Backup API y verificó su integridad antes de escribir. Aplicó los mismos 11 cambios en una transacción. La segunda ejecución aplicó cero. El diagnóstico leído desde el respaldo coincide byte por byte con el original. La copia privada se conserva en `data/diagnosticos/metadatos_documentales/respaldo_pre_migracion.sqlite`. El ZIP incluye su huella y el diagnóstico, sin incluir la base completa.

| Comprobación | Antes y después |
|---|---|
| SHA-256 físico SQLite | `57fb937ee85d11972137879aa38f1db1a4746462c4da727a386b4793f3ffa961` → `d3e9b9847f33155c15bf2af3ba055e2f70c8a9e307aed8ac377aef1c38e6383d` |
| SHA-256 lógico de todas las tablas salvo `versions.perfil_procesamiento` | Idéntico, `4cd1f8c3c1b577b01d9d4fddca566119450d69ee448d501b761ce94fc8edf027` |
| Versiones y corpus | Mismos 12 IDs autorizados, 13 versiones, 565 fragmentos, 384 activos y 74 artículos de 2021 |
| Trazas | 280 filas, cubiertas íntegramente por la huella lógica |
| Colección original y contextual | 565 puntos cada una. Huellas iguales, calculadas con ID, payload y vector de cada punto |

Ninguno de los 1.130 puntos tiene `perfil_procesamiento` en el payload. La colección original almacena tipo estructural, categoría y familia. El enriquecimiento contextual consulta el perfil de familia, que ya era correcto. Ambos validadores pasaron. La corrección no requirió escrituras en Qdrant, recalcular vectores ni procesar PDFs.

## Comparación controlada

Se reprodujeron dos contextos archivados por consulta para C6, C8 y C10. Para aislar el campo incorrecto, ambos lados utilizaron la nomenclatura correcta en los fragmentos sin discrepancia. A conservó la etiqueta errónea en los alias afectados y M aplicó allí la etiqueta de fuente del serializador actualizado. El control A tiene así un propósito causal y no reproduce literalmente todos los rótulos del prompt antiguo. Las demás propiedades de la solicitud, el esquema, las instrucciones, textos, orden, referencias y presupuesto coincidieron byte por byte. C10 no contiene alias afectados y sirve como control de solicitud idéntica. Se alternó el orden por repetición y no se grabaron trazas de aplicación.

| Consulta | Alias modificados por par | Salidas que pasan contrato A → M | Cotejo de interpretación y citas |
|---|---:|---:|---|
| C6 | 6 | 0/2 → 1/2 | M identificó el procedimiento y preservó mejor la recomendación. La salida aceptada añadió una atribución sobre el salón que las citas no respaldan y declaró completa una consulta parcial. |
| C8 | 1 | 1/2 → 0/2 | Ambos omitieron modalidades y dejaron sin responder el número de integrantes que figuraba en la evidencia. Las referencias a requisitos de acceso no sustentan el listado. |
| C10 | 0 | 0/2 → 0/2 | Los dos perfiles declararon respuesta parcial vacía con referencias ajenas al costo. |

Las 12 inferencias terminaron con HTTP 200 de Ollama y `stop`. A y M obtuvieron 1/6 salidas válidas y 0/6 respuestas normativamente adecuadas en el cotejo por IA. Este ensayo no demuestra una mejora consistente de interpretación, citas o validez. Los contextos medidos cubren la etiqueta incorrecta de procedimientos. El serializador y el diagnóstico verifican la corrección de formatos, sin una observación generativa específica sobre ellos.

## Pruebas y reproducción

Pytest completo con `RUN_OLLAMA_INTEGRATION=1` y una copia temporal de la base migrada registró **267 aprobadas, 1 fallida, 0 omitidas** y una advertencia de deprecación de Starlette. Falló `test_calidad_generativa_real_ollama[premisa]`. El modelo marcó la respuesta como `partial`; se esperaba `complete`. El mismo caso ya fallaba en `5b5a5c2`. Las dos pruebas nuevas de registro, migración y serialización pasaron. Vitest registró 27 aprobadas y el build de producción terminó correctamente.

El ZIP contiene los seis contextos fuente en `evidencias/contextos_fuente.json`. Puede usarse ese archivo con `--fuente` al repetir la comparación.

Desde la raíz, con los servicios locales disponibles. El primer comando genera un diagnóstico y el segundo aplica un plan revisado. Para un ensayo, usar `--db` con la misma copia SQLite en ambos.

```sh
umask 077
out=data/diagnosticos/metadatos_repeticion
mkdir -m 700 "$out"
export PYTHONPATH=.:tests
.venv/bin/python scripts/migrar_perfiles_documentales.py --salida "$out/diagnostico.json"
.venv/bin/python scripts/migrar_perfiles_documentales.py --plan "$out/diagnostico.json" --copia "$out/respaldo.sqlite" --salida "$out/migracion.json"
.venv/bin/python tests/run_metadata_comparison.py --fuente data/diagnosticos/etapa3_compresion_extractiva/reproducciones_503.json --salida "$out/comparacion.json"
.venv/bin/python -m pytest -q -ra
npm --prefix frontend test
npm --prefix frontend run build
.venv/bin/python scripts/validate_qdrant_chunks.py
.venv/bin/python scripts/indexar_contextual.py --verify-only
```
