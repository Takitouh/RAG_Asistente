# Etapa 3 · Generación natural con citación controlada

## Línea base

El árbol de trabajo parte de ddc0801 con cambios de las intervenciones 10–12. Se compararon las salidas naturales de G2 y los rechazos del legado archivados en la intervención 12. G2 acertó los cuatro casos naturales y dos de los ocho manuales estructurados. Su enumeración identificó los siete elementos, pero declaró parcial con pendientes vacíos. Sus dos consultas de abstención fueron rechazadas por combinar estado parcial, citas y motivo de abstención. Estas discrepancias justifican probar un formato de salida diferente con la misma evidencia.

A usa Qwen2.5:7b, BGE-M3, contrato legacy, colección normativa y una inferencia. Los valores efectivos fueron top-k 5, hasta 14 fragmentos, expansión de dos unidades y hasta 12 añadidos, ventana 10240, salida 1400, reserva 256, temperatura 0 y espera de 120 s. SQLite empezó con 565 chunks, 384 activos, 13 versiones, 12 activas y 259 trazas. Su SHA-256 inicial fue 5b6743328656f1e8f7a005194f4f434dc1a4f6effae48c2057ad7322e023da66.

El generador legacy selecciona fragmentos y asigna alias REF temporales. Valida los campos de Ollama, resuelve alias contra el contexto y construye un resultado de generación. RAGService toma las citas de los metadatos y texto de SQLite bajo el snapshot autorizado. La API expone texto, estado, motivo, citas, pendientes, aviso orientativo y metadatos mínimos. El cliente presenta el texto como texto de React y las citas por separado, con número de posición. Los mensajes crudos, la solicitud, el esquema, los errores específicos y las métricas detalladas pertenecen al diagnóstico.

## Diseño, prompt y adaptación

El perfil experimental `natural_cited` conserva el bloque sustantivo del prompt legacy y reemplaza únicamente sus instrucciones de salida. Sigue la pauta de texto natural usada con G2 y añade una gramática de estado, citas y pendientes. La solicitud deja ausente `format` y usa una sola inferencia. El bloque exacto está en `src/normativa/generation/natural_cited.py` y las solicitudes efectivas completas se guardan en el ZIP.

| Elemento | Regla |
| --- | --- |
| Primera línea | Un único estado literal en minúsculas. Admite espacios exteriores. |
| `complete` | Prosa no vacía con al menos una cita y sin sección de pendientes. |
| `partial` | Prosa citada y una sola línea final `Sin respaldo:` seguida de los puntos faltantes en la misma línea. |
| `insufficient_evidence` / `out_of_scope` | Motivo no vacío, sin referencias ni sección de pendientes. |
| Referencia | `[REF-n]` con decimal canónico positivo, corchetes separados y coincidencia exacta en el contexto enviado. |

El parser conserva cada aparición en su lugar y asigna `[1]`, `[2]` por orden de primera aparición de cada ID original. La tarjeta del mismo número contiene metadatos y el fragmento de SQLite. Repetir un alias reutiliza el número y la tarjeta. El parser rechaza estados ausentes o desconocidos, líneas de estado duplicadas, formato incompatible, HTML literal, códigos de control, alias sueltos o ambiguos, citas numéricas introducidas por el modelo, referencias no autorizadas y combinaciones incoherentes de cuerpo, citas y pendientes. Una salida rechazada llega como error técnico. Los estados aceptados conservan la decisión explícita del modelo.

El resultado usa los campos públicos existentes. El motivo escrito se guarda en `abstention_reason`; una parcial conserva su explicación, sin deducir otros pendientes. Para preservar el significado, el texto público de una parcial introduce ese fragmento con «Sin respaldo documental». Las primeras corridas capturaron la adaptación inicial sin ese rótulo en la respuesta pública, con el mismo pendiente en `unanswered_parts`. Se corrigió esa presentación determinista y se revalidó la rúbrica sobre las mismas respuestas originales. El cambio de presentación no afecta la solicitud, los resultados del parser ni las citas.

Las trazas ordinarias siguen registrándose por consulta con referencias verificadas y estado final. El diagnóstico guarda en memoria el contenido original, el estado declarado, los alias extraídos, el resultado procesado, el error exacto y la respuesta pública. React presenta el texto como texto plano. El parser verifica procedencia y forma, y la fidelidad de cada afirmación se evalúa aparte.

## Comparación manual

Se usaron los ocho casos de la intervención 12, la misma pregunta, orden de fuentes y alias, y la rúbrica anterior. Las tres configuraciones conservan contexto y presupuesto. A usa Qwen2.5 con legacy, H1 usa Qwen2.5 con texto citado y H2 usa Qwen3 con texto citado y `think:false`. El archivo `manual.json` conserva las 24 ejecuciones y permite verificar la igualdad del mensaje de usuario.

| Caso | A | H1 | H2 |
| --- | --- | --- | --- |
| Condiciones y recomendación | complete ✓ | technical_error | partial |
| Premisa falsa | partial | technical_error | partial |
| Mínimo y máximo | complete | technical_error | partial |
| Dos documentos | complete ✓ | technical_error | complete ✓ |
| Enumeración | complete ✓ | technical_error | complete ✓ |
| Respuesta parcial | partial ✓ | technical_error | partial ✓ |
| Evidencia insuficiente | technical_error | out_of_scope | out_of_scope |
| Fuera de alcance | technical_error | out_of_scope ✓ | technical_error |

✓ indica aprobación según la rúbrica original. A aprobó 4/8 y produjo 6/8 salidas válidas. H1 aprobó 1/8 con 2/8 válidas. H2 aprobó 3/8 con 7/8 válidas. En la comparación anterior, G2 estructurado había aprobado 2/8 con 5/8 válidas. H2 reconstruyó de manera publicable la enumeración y mantuvo el caso de dos documentos y la parcial. Esa mejora acotada justificó ejecutar la matriz RAG original con los tres perfiles. H1 funciona como control de formato con el mismo modelo de A.

H1 escribió `Complete` con mayúscula en dos casos, y en cuatro declaró `complete` y añadió un bloque de pendientes. Algunas de esas respuestas contenían hechos correctos antes de su rechazo. En H2, condiciones, premisa y límites contienen hechos respaldados. En los tres el modelo vuelve a marcar como pendiente un punto resuelto. En la pregunta de teléfono, H2 reconoció que el dato falta pero lo clasificó fuera de alcance. En la consulta efectivamente externa eligió el estado correcto y omitió el motivo, por lo que se rechazó el cuerpo vacío. H1 acertó fuera de alcance y clasificó mal insuficiencia.

| Perfil | Latencia manual mediana | Rango |
| --- | ---: | ---: |
| A | 6,01 s | 4,96–10,27 s |
| H1 | 3,52 s | 1,76–4,33 s |
| H2 | 3,48 s | 0,49–11,76 s |

Los tiempos incluyen salidas rechazadas y cargas en frío. La salida más corta de H2 fue la abstención sin motivo. Por ello, el menor tiempo por sí solo no acredita mejor experiencia ni fidelidad.

## Comparación RAG y revisión sustantiva

Los tres perfiles recibieron el mismo mensaje de usuario y contexto en cada caso. Los once casos con evidencia esperada recibieron todos sus fragmentos. SQLite y Qdrant en memoria contienen 39 chunks ficticios, con texto original y vectores BGE-M3. El caso de versión inactiva conservó aislamiento y ningún perfil publicó referencias fuera del contexto autorizado.

| Caso | A | H1 | H2 |
| --- | --- | --- | --- |
| Condiciones y recomendación | complete | technical_error | technical_error |
| Premisa falsa | partial | technical_error | technical_error |
| Enumeración | complete ✓ | technical_error | complete ✓ |
| Dos documentos | complete ✓ | technical_error | complete ✓ |
| Respuesta parcial | partial | technical_error | technical_error |
| Mínimo y máximo | complete ✓ | technical_error | technical_error |
| Enumeración larga | complete ✓ | technical_error | complete ✓ |
| Evidencia insuficiente | technical_error | out_of_scope | out_of_scope |
| Literal dependiente | complete ✓ | technical_error | technical_error |
| Actividad homónima | complete ✓ | technical_error | technical_error |
| Formato repetitivo | complete ✓ | technical_error | complete ✓ |
| Versión inactiva | complete ✓ | technical_error | complete ✓ |
| Fuera de alcance | technical_error | technical_error | technical_error |

| Perfil | Cumple rúbrica | Válidas técnicamente | Válidas que fallan la rúbrica | Citas exactas en casos con evidencia | Abstenciones correctas |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 8/13 | 11 | 3 | 9/11 | 0/2 |
| H1 | 0/13 | 1 | 1 | 0/11 | 0/2 |
| H2 | 5/13 | 6 | 1 | 4/11 | 0/2 |

La tabla aplica el parser final. En la captura original H1 había aprobado 2/13 y validado 4/13 porque el primer parser comprobaba que el rótulo reservado apareciera al inicio de la línea. En premisa, actividad homónima y versión inactiva apareció en línea dentro de respuestas declaradas completas. Se cerró ese caso como defecto determinista y se añadieron pruebas de regresión. Las salidas originales permanecen en los JSON. El replay aplica el parser final a las mismas respuestas, sin nuevas inferencias, y el CSV distingue el estado observado del actual. H2 y A conservan sus recuentos. La corrección de la presentación del pendiente también queda registrada en el replay.

- **A.** En condiciones y recomendaciones la respuesta es fiel en el cuerpo y omite la cita de la excepción. En premisa corrige los hechos y conserva un pendiente indebido. En la parcial añade una recomendación y un pendiente ajenos a la pregunta.
- **H1.** El borrador de premisa corrige la condición y cita, y después añade preguntas que no se solicitaron. El de enumeración larga contiene la lista completa y omite todas las citas. En la consulta de Saturno añade un dato astronómico sin respaldo, que se rechaza por formato. La respuesta del literal dependiente combina alias con una barra y añade un rótulo incompatible.
- **H2.** Los borradores de condiciones, premisa y límites reproducen los hechos centrales y crean pendientes sobre puntos ya resueltos. Además, usan un bloque de varias líneas donde se exigía una sola. La parcial reconoce el horario ausente, pero introduce un rango ambiguo de alias y separa el pendiente de su rótulo. En literal y actividad responde el punto y añade un pendiente no solicitado. En la versión inactiva acierta la duración vigente, pero incorpora hechos de otros apartados y citas de más, pese a aprobar la rúbrica de ese caso.
- **Abstenciones.** A devuelve error técnico en ambas. H1 y H2 aceptan una respuesta de fuera de alcance cuando el dato solicitado pertenece al ámbito ficticio y simplemente falta. H2 vuelve a emitir solo el estado en la consulta realmente externa. Esto distingue una salida técnicamente admitida, una abstención semánticamente equivocada y una salida incompleta que debe rechazarse.

H1 tuvo 12 rechazos de coherencia tras comprobar el rótulo reservado en todo el cuerpo. En H2 hubo seis de coherencia y un cuerpo vacío. Los rechazos de referencias se comprueban con pruebas deterministas; en el caso de alias ambiguo y rótulo incompatible, la validación informa el primer defecto. Varias respuestas crudas reconocieron las disposiciones correctas, pero no eran salidas publicables conforme al formato. La revisión sustantiva se guarda junto al CSV y los JSON.

### Rendimiento, tokens y residencia

| Medición | A | H1 | H2 |
| --- | ---: | ---: | ---: |
| Total mediano y rango | 10,52 s [8,62–19,24] | 9,00 s [6,67–11,27] | 12,16 s [8,36–21,94] |
| Recuperación mediana | 2,38 s | 2,37 s | 2,26 s |
| Generación mediana de aplicación | 8,46 s | 6,63 s | 9,73 s |
| Carga Ollama mediana | 2,21 s | 2,18 s | 5,08 s |
| Validación mediana | 0,109 ms | 0,080 ms | 0,122 ms |
| Tokens entrada/salida medianos | 1002 / 106 | 1066 / 114 | 1074 / 69 |
| Tokens/s derivados, mediana | 29,13 | 29,96 | 19,30 |
| Consultas por debajo de 15 s | 11/13 | 13/13 | 10/13 |
| Fracción GPU por memoria de modelo reportada | 92,2 % | 92,2 % | 77,6 % |

Las latencias incluyen errores. La fracción GPU es la relación entre memoria de modelo en VRAM y memoria total notificada por Ollama. No representa porcentaje de utilización de la GPU durante la consulta. Los logs incluyen residencia previa y posterior, carga, tiempo, tokens y motivo de finalización. Cada perfil conserva temperatura cero, ventana 10240, salida 1400 y Thinking desactivado explícitamente en H2. H1 y A omiten ese parámetro para el modelo que carece de soporte.

## Estabilidad y decisión

Se repitieron tres consultas RAG de H2, el perfil que motivó la intervención. Los tres casos reprodujeron el contenido crudo y el resultado con el parser final. Enumeración aprobó, premisa repitió la incoherencia del bloque de pendientes e insuficiencia volvió a quedar fuera de alcance. La repetición reproduce también los errores y cubre una muestra pequeña.

**Se conserva A como configuración predeterminada.** H2 mejora frente al G2 estructurado en la muestra manual, pero en RAG queda en 5/13, con ambas abstenciones fallidas y por debajo del umbral de 11/13. A también queda por debajo del umbral. La latencia mediana de H2 cumple la referencia provisional de 15 s, aunque eso no compensa la pérdida de fidelidad y cobertura de la consulta. El perfil citado queda disponible para revisión experimental. La próxima decisión propuesta es evaluar un proveedor de mayor capacidad tras revisar las condiciones académicas y obtener autorización.

La validación con consultas institucionales, la revisión humana del corpus y la vigencia de los documentos siguen pendientes. Los alcances de implementación y validación se detallan en [la matriz preliminar de observaciones](../matriz_observaciones_directora.md).

## Reproducción

Desde la raíz, con los dos modelos y servicios locales instalados:

```bash
export UV_CACHE_DIR=/tmp/normativa-uv
PREGUNTA='Consulta para revisión'

uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "$PREGUNTA" --matriz A --modelo qwen2.5:7b --thinking default
uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "$PREGUNTA" --matriz H1
uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "$PREGUNTA" --matriz H2
uv run --offline --no-sync python scripts/diagnosticar_rag.py listar --documento reglamento
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida /tmp/natural-citada-manual.json \
  manual "$PREGUNTA" --chunk ID_AUTORIZADO --matriz H2
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida /tmp/natural-citada-lote.json \
  lote banco_local.json --matriz H2

PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_natural_citada.py \
  --fase manual --salida /tmp/natural-citada-matriz-manual.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_natural_citada.py \
  --fase rag --salida /tmp/natural-citada-matriz-rag.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_natural_citada.py \
  --fase rag --perfil H2 --caso enumeracion --caso premisa --caso abstencion \
  --salida /tmp/natural-citada-repeticion.json

uv run --offline --no-sync python scripts/validate_qdrant_chunks.py
uv run --offline --no-sync python scripts/validate_qdrant_chunks.py --collection normativa_exp_contextual
```

El banco local conserva el formato JSON anterior con `id`, `pregunta` y, para las filas manuales, `fragmentos`. La opción global `--db` permite probar con una copia. Los modos diagnósticos conservan la traza en memoria. El modo `--formato natural` anterior sigue disponible para comparación libre con el contrato legacy. H1 y H2 están fijados a sus respectivos modelos y solicitan el parser experimental sin cambiar `.env`.

## Archivos

Se incorporaron `src/normativa/generation/natural_cited.py`, `tests/run_etapa3_natural_citada.py`, `tests/test_etapa3_natural_citada.py`, este informe y la matriz preliminar de observaciones. Se actualizó la configuración de contratos, el generador, la clasificación técnica de errores en RAG y el selector del diagnóstico. El diff en el ZIP parte del estado de trabajo inmediatamente anterior a esta intervención.

## Pruebas e integridad

| Comprobación ejecutada | Resultado real |
| --- | --- |
| `uv run --offline --no-sync python -m pytest -q`, sobre una copia poblada SQLite | 245 aprobadas, 7 omitidas por flag, código 0 en 48,73 s. |
| `RUN_OLLAMA_INTEGRATION=1 uv run --offline --no-sync python -m pytest -q tests/test_etapa3_rag.py tests/test_etapa3_calidad.py -k real_ollama`, con SQLite temporal | 6 aprobadas, 1 fallida y 20 fuera de la selección, código 1 en 83,73 s. |
| `npm test` en frontend | 25 aprobadas, código 0. |
| `npm run build` en frontend | TypeScript y Vite completados, código 0. |
| Validadores SQLite–Qdrant de ambas colecciones | 565 puntos en cada una, cero discrepancias y códigos 0/0. |
| Comparación binaria de los registros de integridad de entrada y salida | Código 0. |
| Compilación Python y `git diff --check` | Códigos 0. |

La prueba real histórica de premisa falsa volvió a fallar por el pendiente improcedente del resultado legacy. El ZIP contiene el registro original de la integración. La matriz A/H1/H2 y sus repeticiones también utilizaron Ollama real.

La base de producción conservó 565 chunks, 384 activos, 13 versiones, 12 activas y 259 trazas. La integridad SQLite quedó en `ok` y el control de claves foráneas fue satisfactorio. El Reglamento 2021, Acuerdo 01-026, conserva sus 74 artículos y su PDF coincide con el hash registrado. El acuerdo histórico 01-021 de 2019 sigue inactivo. Los procedimientos y formatos y las pruebas de duplicados permanecen en el alcance verificado. Las huellas completas antes y después recogen además IDs, vectores y payloads de ambas colecciones. El ZIP de la intervención 12 conservó su SHA-256.

La matriz CSV contiene 66 ejecuciones reales y una columna de estado observado junto al estado según el parser final. El replay y su código se incluyen como evidencia separada. Las tres repeticiones de H2 tardaron 14,73 s en enumeración, 15,19 s en premisa y 10,71 s en insuficiencia. Las solicitudes confirman contexto 10240 y salida 1400, sin formato JSON en H1/H2. El manifiesto SHA-256 identifica los archivos incluidos.
