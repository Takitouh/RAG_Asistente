# Etapa 3 · Contrato generativo y embeddings contextualizados

## Estado inicial

La línea base parte del commit `ddc0801`. Se conservaron el [prompt efectivo](10_prompt_linea_base.txt), el [esquema efectivo](10_esquema_linea_base.json) y el [inventario inicial](10_linea_base.md). El [informe anterior](09_diagnostico_contexto_generacion.md) y sus [resultados](09_resultados_experimentos.json) corresponden a un experimento distinto.

Qwen2.5:7b, BGE-M3 y temperatura 0 para toda la matriz. La recuperación conserva top-k 5, máximo de contexto 14, ventana de 10240, salida de 1400, reserva de plantilla de 256, expansión de dos unidades y hasta 12 fragmentos añadidos. El estimador efectivo en las pruebas reales fue Qwen2 BPE. El espacio disponible para fragmentos se descuenta según el tamaño de cada prompt y esquema, con el mismo límite total.

## Contrato y diagnóstico

El contrato `legacy` mantiene `status`, `answer`, `used_chunk_ids`, `abstention_reason` y `unanswered_parts`. El modelo debe coordinar estado, motivo, pendientes, texto y citas. En particular, el estado parcial expresa dos veces si queda algo pendiente. El motivo de abstención añade otro campo condicionado a ese estado.

El contrato experimental `compact` pide `outcome` (`answered`, `insufficient_evidence` o `out_of_scope`), `answer`, `used_chunk_ids` y `unanswered_parts`. El backend deriva `partial` de una lista de pendientes con elementos y genera el motivo general de abstención a partir de `outcome`. Conserva la forma de la API y aplica las mismas comprobaciones de evidencia, coherencia y citas. El prompt conserva las instrucciones sobre premisas falsas, condiciones, excepciones, preguntas compuestas, obligaciones y límites temporales. Cada consulta usa como máximo una inferencia generativa.

| Clasificación de traza | Ejemplos de código |
| --- | --- |
| Generación | `provider_communication`, `provider_protocol`, `timeout`, `incomplete_generation`, `token_budget` |
| Validación estructural | `invalid_json`, `schema_violation`, `field_incoherence` |
| Validación de referencias | `reference_not_found`, `reference_outside_context`, `reference_placement`, `reference_resolution` |
| Sistema | `internal_error` |
| Resultado válido | `complete`, `partial`, `insufficient_evidence`, `out_of_scope` |

Una salida rechazada llega al frontend mediante el HTTP 503 y el estado `technical_error` que ya procesa el cliente. Se guarda como error en la traza. La detección de identificadores de chunk ajenos se limita a comprobar su existencia para clasificar el rechazo. La evidencia y las citas se resuelven exclusivamente dentro del snapshot autorizado.

El diagnóstico captura la solicitud, los campos públicos del sobre de Ollama, el contenido original, el JSON interpretado, el estado y las referencias declaradas, el resultado de validación y la respuesta final. Las exportaciones se guardan con permisos 0600. Se filtran campos privados, credenciales configuradas, patrones de secretos y razonamiento etiquetado. Para un sobre inválido se expone el fallo de protocolo y el estado HTTP. En producción, los detalles de la solicitud y del modelo quedan fuera de la respuesta pública y de la captura persistente.

En `ollama_metrics`, los recuentos y duraciones en nanosegundos proceden del proveedor. En `derived_metrics`, el rendimiento en tokens/s se calcula como `eval_count × 1e9 / eval_duration` cuando ambos datos están presentes y el tiempo es positivo. `timings_ms` se mide en la aplicación e incluye recuperación, selección, generación y validación. Las métricas omitidas por Ollama se dejan ausentes.

## Auditoría de embeddings

El indexador de producción vectoriza `chunk.texto`. En el corpus real, los chunks reglamentarios suelen incluir el capítulo, artículo y subdivisión como rótulo. Los procedimientos suelen incluir código, numeral, nombre y actividad, y el cuerpo puede traer descripción, responsable y registro. Los formatos suelen incluir código, encabezado y página. Nombre oficial, perfil y versión se encuentran dispersos entre rótulos y metadatos. El cuerpo superior de un literal se vectoriza en su propio punto. SQLite conserva campos de posición que la entrada original de BGE-M3 usa solo cuando el parser ya los escribió en el texto.

| Perfil según la familia | Chunks | Caracteres originales mín / mediana / máx | Tokens estimados Qwen2 mín / mediana / máx | Caracteres contextualizados mín / mediana / máx | Menores de 200 caracteres |
| --- | ---: | --- | --- | --- | ---: |
| Reglamento | 391 | 86 / 332 / 2132 | 28 / 88 / 579 | 205 / 539 / 2366 | 72 |
| Procedimiento | 64 | 112 / 625,5 / 3611 | 33 / 180 / 914 | 242 / 873,5 / 3656 | 4 |
| Formato | 110 | 173 / 912,5 / 3896 | 38 / 294 / 1216 | 286 / 1080,5 / 4056 | 2 |

Las estimaciones por fragmento usan el vocabulario local de Qwen2 y sirven para comparar tamaños. Ollama declara para BGE-M3 `bert.context_length=8192` y `bert.embedding_length=1024`. El indexador experimental pidió `truncate:false`; Ollama procesó los 565 textos y reportó 106481 tokens de entrada agregados en 36 lotes. Un numeral breve, como el rótulo de responsable de un proceso, puede ser una unidad recuperable. Un literal breve puede requerir el cuerpo del artículo para saber a quién se aplica.

Se observó que `versions.perfil_procesamiento` figura como reglamento en las 13 versiones del SQLite local, incluidas las familias de procedimientos y formatos. El enriquecedor toma el perfil de `families` y el tipo de unidad de `chunks`. El diagnóstico aún muestra el perfil de versión que recibe el generador de producción como parte del contexto exacto. Esta discrepancia queda disponible para revisión documental.

## Enriquecimiento y separación de evidencia

`contextual-v1` conserva el original en SQLite y en `payload.text`. Genera `embedding_text` con un máximo predeterminado de 600 bytes UTF-8 añadidos, configurables mediante `EMBED_CONTEXT_MAX_BYTES`. Se guarda el modelo, estrategia, límite, origen de cada adición y limitaciones. El cuerpo del fragmento va primero.

- En reglamentos y acuerdos, el padre se identifica por versión, documento, capítulo, clase, número y ordinal de artículo y, cuando corresponde, parágrafo. Se añade un cuerpo superior completo si hay un único candidato y cabe en el límite. Se omitió en 45 ocasiones por presupuesto y en 19 por ambigüedad. Se añadió un cuerpo de artículo en 155 fragmentos.
- En procedimientos, se reutilizan el título y código de la familia, versión y datos del propio fragmento, incluidos sus rótulos. El enriquecimiento trabaja con la propia actividad y sus metadatos.
- En formatos, se aprovechan código, nombre, versión y sección o página disponible. La limpieza de 77 representaciones retiró líneas aisladas de paginación o del encabezado de área en los bordes. Las instrucciones del cuerpo se conservan. La finalidad se conserva cuando el documento la presenta en el texto o en el título; el enriquecedor no la infiere.
- Los rótulos detectados en el texto se omiten en el contexto añadido. Algunas variantes de rótulos comparten términos, por ejemplo en procedimientos con títulos largos y ubicaciones abreviadas. Se registran los padres ausentes, ambiguos y fuera del presupuesto.

Ejemplos de datos reales usados para auditar la transformación:

| Fragmento | Original, extracto | Entrada contextual, diferencia |
| --- | --- | --- |
| `uts_tg_2021_art_19_inc_e` | «velar por el debido cumplimiento de la normatividad sobre propiedad intelectual.» | Añade el cuerpo superior «Son funciones del director de Trabajo de Grado» desde `uts_tg_2021_art_19_cuerpo`, la identidad documental y Acuerdo 01-026. |
| `uts_tg_2021_art_8_inc_e` | Rótulo del inciso y «Práctica». | Añade identidad y versión. Registra cuerpo superior ambiguo. |
| `ver_p_dc_28_v3_subnum_7_1_act_8` | Numeral 7.1, actividad 8, descripción, responsable y registro. | Añade nombre oficial, versión 3.0 y título del capítulo. |
| `ver_f_dc_128_v2_p10_s1` | Incluye «PÁGINA 10», «DOCENCIA» y «DE 24» en líneas separadas. | Retira esas líneas de la entrada vectorial y conserva el título, código, ubicación y versión. |

El canal semántico entrega IDs y la etapa generativa obtiene evidencia y citas de SQLite. La búsqueda léxica y las reglas de expansión se mantienen. Una condición del artículo superior solo puede respaldar la respuesta si su cuerpo original forma parte del contexto seleccionado. La cobertura sigue limitada por el ranking, expansión y presupuesto.

## Colección experimental e integridad

`normativa_exp_contextual` separa el ensayo vectorial de la colección `normativa`. Usa BGE-M3, Cosine, dimensión 1024, los mismos UUID deterministas, versiones y payload documental. El indexador abre SQLite en modo lectura, verifica los puntos originales, comprueba filtros keyword, comprueba dimensiones y valores finitos, y escribe por lotes con espera de confirmación. Una repetición verifica y omite los puntos existentes. Si se encuentra un payload de otra estrategia o de otro snapshot, el comando se detiene y permite elegir una colección separada. La ruta CLI usa un bloqueo local por nombre de colección.

Se comprobaron 565 puntos en ambas colecciones, cero discrepancias de correspondencia y 565 verificados con cero pendientes al repetir la indexación. La construcción inicial tomó 20,70 s. El hash de SQLite fue idéntico al de la línea base tras la indexación. Se reconfirmaron 13 versiones, 12 activas, 565 chunks y 384 activos. Una prueba existente de API agregó dos trazas de saludo durante dos pasadas de pytest, por lo que el total final es 259 y el hash binario cambió. Las 257 trazas de partida siguen presentes. La prueba y los arranques de API correspondientes se aislaron con SQLite temporal. Las dos trazas añadidas quedaron registradas. SQLite devolvió `integrity_check=ok` y ninguna violación de claves foráneas. El PDF local de 2021 coincide con el SHA-256 registrado, y SQLite contiene sus 74 artículos numerados del 1 al 74. El histórico de 2019 permanece inactivo. Una búsqueda por el hash del PDF auténtico encontró exactamente el registro existente.

## Diseño y evaluación de recuperación

| Perfil | Contrato | Embeddings |
| --- | --- | --- |
| A | Legacy | Originales |
| B | Compacto | Originales |
| C | Legacy | Contextualizados |
| D | Compacto | Contextualizados |

Se conservaron los ocho casos anteriores y se añadieron cinco para un total de trece consultas ficticias. Los fragmentos pertinentes, hechos, citas y estados esperados están predefinidos en el ejecutor. Se comprueba aparte el hash duplicado y se incluye una versión inactiva con una disposición incompatible. El SQLite temporal y Qdrant en memoria del ensayo aíslan las fuentes ficticias. El índice sintético contiene 39 puntos por estrategia. Ambos reciben embeddings locales reales; el indexado original usa el texto original y el contextualizado usa la representación enriquecida.

La recuperación se ejecuta sin inferencia generativa. Precisión a K usa K como denominador, y recall y MRR se calculan sobre los casos con evidencia esperada. Se mide redundancia como texto exactamente repetido dentro de la misma versión. La expansión se mide sobre todos los candidatos expandidos, antes de la selección generativa. Los exportes por caso permiten seguir el ranking y los fragmentos elegidos.

| Estrategia | Canal | Recall@5 | Precisión@5 | MRR@5 | Redundancia exacta media |
| --- | --- | ---: | ---: | ---: | ---: |
| Original | Semántico | 0,891 | 0,338 | 0,894 | 0 |
| Contextual | Semántico | 0,898 | 0,354 | 0,909 | 0 |
| Ambas | Léxico | 0,840 | 0,323 | 0,894 | 0 |
| Ambas | Híbrido | 0,898 | 0,354 | 0,909 | 0 |

En la enumeración larga, el canal semántico pasó de 3 a 4 IDs pertinentes de 13. El híbrido recuperó 4 al inicio y la expansión incorporó los 13 en ambas estrategias. Literal dependiente, caso de dos documentos, límites, actividad homónima, formato repetitivo y versión activa conservaron su cobertura esperada en las dos recuperaciones híbridas. La cobertura media de evidencia expandida fue 1,000 para ambas. La indexación sintética tomó 836 ms y 764 ms respectivamente, y Ollama reportó 3668 y 5325 tokens de entrada. Una única pasada con orden fijo permite observar tiempos, sin separar el efecto de calentamiento.

Las medianas de embedding y búsqueda semántica, respectivamente, fueron 103,48 y 1,32 ms para el índice original, y 99,69 y 1,30 ms para el contextual en la fase de recuperación independiente. La búsqueda léxica fue de 3,24 y 3,19 ms. Estas latencias incluyen un almacén local en memoria y no estiman el tiempo de red de Qdrant en Docker.

## Generación y decisión

Se ejecutaron 52 consultas con Ollama real. Cada perfil tuvo el mismo conjunto de 13 casos y los 11 casos con evidencia esperada recibieron todos sus fragmentos pertinentes. Dentro de cada par A/B y C/D se enviaron los mismos IDs de evidencia en el mismo orden. La rúbrica incluye contenido, cobertura, citas y estado esperado. Las citas exactas de la tabla corresponden a esos 11 casos con evidencia esperada.

| Perfil | Rúbrica completa / 13 | Validadas / 13 | Citas exactas / 11 | Errores estructurales | Errores de referencias | Tiempo total mediano |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 8 | 11 | 9 | 2 | 0 | 10,50 s |
| B | 5 | 6 | 5 | 7 | 0 | 9,05 s |
| C | 6 | 9 | 6 | 3 | 1 | 10,71 s |
| D | 4 | 4 | 3 | 9 | 0 | 8,01 s |

| Perfil | Entrada real mediana | Salida real mediana | Carga mediana Ollama | Evaluación entrada mediana | Generación mediana Ollama | Total mediano Ollama | Tokens/s derivados, mediana |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 1002 | 106 | 2,17 s | 0,50 s | 3,53 s | 8,13 s | 29,97 |
| B | 965 | 72 | 2,19 s | 0,49 s | 2,38 s | 6,65 s | 29,95 |
| C | 1074 | 105 | 2,19 s | 0,55 s | 3,55 s | 8,30 s | 29,95 |
| D | 1037 | 57 | 2,19 s | 0,54 s | 1,90 s | 5,62 s | 29,88 |

Las medianas incluyen las salidas rechazadas. Los perfiles compactos emitieron menos tokens y más respuestas inválidas. En la generación RAG, la etapa del embedding tuvo medianas cercanas a 2,35 s y la llamada generativa a Ollama reportó aproximadamente 2,2 s de carga. Las medianas de fases son marginales y pueden sumar un valor distinto del total mediano.

| Caso | A | B | C | D |
| --- | --- | --- | --- | --- |
| Condiciones y excepción | complete | complete | complete | technical_error |
| Premisa falsa | partial | technical_error | partial | technical_error |
| Enumeración | complete ✓ | technical_error | complete ✓ | technical_error |
| Dos documentos | complete ✓ | complete ✓ | complete ✓ | complete ✓ |
| Respuesta parcial | partial | technical_error | technical_error | technical_error |
| Límites mínimo y máximo | complete ✓ | complete ✓ | complete | technical_error |
| Enumeración larga | complete ✓ | complete ✓ | complete ✓ | complete ✓ |
| Evidencia insuficiente | technical_error | technical_error | technical_error | technical_error |
| Literal dependiente | complete ✓ | technical_error | technical_error | technical_error |
| Actividad homónima | complete ✓ | complete ✓ | complete ✓ | complete ✓ |
| Formato repetitivo | complete ✓ | technical_error | complete ✓ | technical_error |
| Versión inactiva | complete ✓ | complete ✓ | complete ✓ | complete ✓ |
| Consulta fuera de alcance | technical_error | technical_error | technical_error | technical_error |

✓ indica que la consulta cumplió todos los criterios de la rúbrica. La verificación de contenido usa hechos y términos fijados antes de la ejecución. Se complementó con lectura diagnóstica de fallos representativos. El experimento no mide la exactitud institucional.

- En condiciones y excepción, A y C expresaron los plazos y la voluntariedad. A omitió la cita de la excepción y C omitió la de la recomendación.
- A y C corrigieron parte de la premisa falsa y declararon el resultado parcial. C introdujo en los pendientes un enunciado que contradecía su propio texto. Para la pregunta parcialmente respondible, A añadió un pendiente que el usuario no había solicitado.
- En límites, C omitió el mínimo de la excepción aunque tuvo los dos fragmentos. En el literal dependiente, C colocó una referencia en la prosa y la validación la rechazó.
- En B y D se observó `answered` con texto vacío y referencias presentes, y `insufficient_evidence` con listas que debían estar vacías. Ambos estados exigían rechazar esas salidas.
- Los cuatro perfiles fallaron los dos casos que requerían abstención. Los ocho resultados se clasificaron como fallos técnicos. Todas las consultas excluyeron la fuente inactiva del ranking, del contexto y de las citas.

**Decisión.** A se mantiene como candidata y configuración predeterminada. El contrato compacto redujo la tasa de aceptación y el cumplimiento de la rúbrica sobre ambos índices. Los embeddings contextualizados mejoraron el ranking semántico de la enumeración larga, con cobertura híbrida igual y menor calidad generativa agregada. C queda habilitado para evaluación independiente y D como comparación experimental. Estas mediciones estudian mecanismos de recuperación y generación con un corpus ficticio y una pasada principal. Los dictámenes institucionales y la vigencia de las fuentes requieren revisión humana.

El diagnóstico completo de la ejecución está en `data/diagnosticos/etapa3_matriz_ad.json` y conserva respuestas originales, motivos de rechazo, resultados y tiempos por consulta. En esa pasada se exportó la entrada contextual reconstruida desde el mismo snapshot. La ruta actual de diagnóstico RAG también puede comprobar la representación almacenada en Qdrant.

## Verificación final

| Comprobación ejecutada | Resultado |
| --- | --- |
| `uv run --offline --no-sync python -m pytest -q`, con copia temporal poblada de SQLite | 183 aprobadas, 7 omitidas por el flag de integración. Código 0, 41,80 s. |
| `RUN_OLLAMA_INTEGRATION=1 uv run --offline --no-sync python -m pytest -q tests/test_etapa3_rag.py tests/test_etapa3_calidad.py -k real_ollama` | 6 aprobadas, 1 fallida y 20 fuera de la selección. Código 1, 84,45 s. |
| `npm test` en `frontend` | 25 aprobadas en 4 archivos. Código 0. |
| `npm run build` en `frontend` | TypeScript y Vite completados. Código 0. |
| `scripts/validate_qdrant_chunks.py`, ambas colecciones | 565 puntos en cada una y cero discrepancias. |
| `scripts/indexar_contextual.py --verify-only` y repetición de indexación | 565 verificados, cero pendientes. |
| Repetición real de respuesta parcial y literal dependiente | 8 consultas. Coincidieron el estado y el contenido original del modelo en las 8. |
| Diagnóstico manual real | Código 0, resultado `complete`, un fragmento autorizado y su cita. |
| Diagnóstico RAG real con colección contextual | Código 0, resultado `complete`, 16 representaciones leídas de Qdrant, 11 fragmentos enviados y 11 citas resueltas contra SQLite. |
| `git diff --check` y compilación de Python | Código 0. |

La integración que falló fue `test_calidad_generativa_real_ollama[premisa]`. El modelo corrigió la premisa y citó la evidencia, pero clasificó como pendiente una corrección ya realizada. La prueba conserva su criterio original. Se guardaron `etapa3_integracion_ollama.log`, `etapa3_repeticion.json`, `etapa3_manual_verificacion.json` y `etapa3_rag_contextual_verificacion.json` en `data/diagnosticos/`. Las dos verificaciones del diagnóstico comprueban el flujo técnico con fuentes reales.

Las dos trazas de saludo de pytest están fechadas el 28 de noviembre a las 20:27:45 y 20:30:14, hora de Bogotá. El SHA-256 de la base real antes y después de la última suite aislada fue `5b6743328656f1e8f7a005194f4f434dc1a4f6effae48c2057ad7322e023da66`. Los artefactos anteriores de la etapa 3 conservan sus hashes iniciales.

## Reproducción y diagnóstico

Ejecutar desde la raíz del proyecto, con Qdrant y Ollama locales y la instalación existente de uv. En esta sesión el caché de uv se dirigió a `/tmp/normativa-uv`; puede omitirse ese ajuste si el caché habitual es escribible.

```bash
export UV_CACHE_DIR=/tmp/normativa-uv
mkdir -p data/diagnosticos
uv run --offline --no-sync python scripts/indexar_contextual.py
uv run --offline --no-sync python scripts/indexar_contextual.py --verify-only
uv run --offline --no-sync python scripts/validate_qdrant_chunks.py
uv run --offline --no-sync python scripts/validate_qdrant_chunks.py --collection normativa_exp_contextual

PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_contextual.py --salida data/diagnosticos/etapa3_matriz_ad.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_contextual.py --solo-recuperacion --salida data/diagnosticos/etapa3_recuperacion.json

PREGUNTA='Escriba aquí su consulta'
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/a.json rag "$PREGUNTA" --embeddings original --contrato legacy
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/b.json rag "$PREGUNTA" --embeddings original --contrato compact
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/c.json rag "$PREGUNTA" --embeddings contextual --contrato legacy
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/d.json rag "$PREGUNTA" --embeddings contextual --contrato compact

uv run --offline --no-sync python scripts/diagnosticar_rag.py listar --documento reglamento
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/manual-a.json manual "$PREGUNTA" --chunk ID_AUTORIZADO --contrato legacy
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/manual-d.json manual "$PREGUNTA" --chunk ID_AUTORIZADO --contrato compact --embeddings contextual
```

El modo manual permite probar el generador con los mismos IDs en ambos contratos. La selección de embeddings en ese modo etiqueta la representación del fragmento; la consulta ya tiene un conjunto de IDs dado. En los reportes, `provenance=qdrant` indica que la entrada vectorial se leyó de la colección y `provenance=reconstructed` indica que se reconstruyó a partir de SQLite. El perfil histórico `--perfil base` sigue disponible para repetir el experimento anterior. Para A–D se usa el perfil actual. `--coleccion` permite seleccionar un nombre alternativo compatible y `--collection` indica un destino alternativo al indexador y al validador. El diagnóstico usa las trazas en memoria y devuelve código 1 para un error técnico y 2 para un contexto manual incompleto.

Para evaluar temporalmente C desde la API local se puede iniciar el proceso así:

```bash
RAG_EMBEDDING_STRATEGY=contextual RAG_GENERATION_CONTRACT=legacy \
  uv run --offline --no-sync uvicorn normativa.api.main:app
```

La escritura documental conserva `QDRANT_COLLECTION` como destino. Los valores predeterminados de la app siguen en A. La colección contextual refleja el snapshot verificado de esta intervención. Si posteriormente cambia el corpus o el presupuesto de enriquecimiento, se debe validar la correspondencia y construir una colección con nombre distinto si cambian los payloads.

## Relación con las observaciones de la directora

- **1. Versión del Reglamento.** Se verificaron el archivo local, sus artículos, los IDs, páginas y el aislamiento de 2019. La vigencia institucional y la revisión humana documental continúan pendientes.
- **2. Procedimientos y formatos.** El ensayo aporta representación separada para actividades y formatos y un control de consultas que cruzan fuentes. La evaluación con las fuentes institucionales queda a cargo de la revisión independiente.
- **3. Fidelidad y abstención.** Las fallas técnicas aparecen separadas en trazas y métricas. Una respuesta estructuralmente aceptada también puede fallar fidelidad, cobertura o citas. La observación se mantiene abierta para evaluación institucional.
- **5. Rendimiento.** Quedaron registradas las latencias de cada etapa y las métricas reales de Ollama, con tiempos de aplicación por separado.
- **6 y 7. Metodología y validación.** El experimento separa las dos hipótesis y conserva casos, expectativas previas, respuestas y fallos. Las diez consultas de la directora y el banco definitivo de treinta preguntas quedan para la validación independiente.

## Archivos

| Archivo nuevo | Uso |
| --- | --- |
| `src/normativa/retrieval/embedding_context.py` | Transformación determinista y lectura del snapshot. |
| `scripts/indexar_contextual.py` | Construcción y verificación reanudable de la colección experimental. |
| `tests/run_etapa3_contextual.py` | Matriz sintética A–D y recuperación independiente. |
| `tests/test_etapa3_contextual.py` | Regresiones de separación, redacción diagnóstica y contrato. |
| `10_linea_base.md`, `10_prompt_linea_base.txt`, `10_esquema_linea_base.json` y este informe | Evidencias de línea base y evaluación. |

Se modificaron `.env.example`, `scripts/diagnosticar_rag.py`, `src/normativa/config.py`, `src/normativa/generation/{generator,providers,rag_service}.py`, `src/normativa/retrieval/retriever.py`, `tests/{test_etapa3_rag,test_rag_engine,test_rag_fixes,test_api_v3_extensions}.py`.
