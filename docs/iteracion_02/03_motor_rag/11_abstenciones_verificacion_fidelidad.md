# Etapa 3 · Abstenciones y verificación de fidelidad

## Inicio y causas demostradas

Git partió de `ddc0801` con el trabajo de la intervención 10 en el árbol de trabajo. Se conserva como línea base A el prompt y esquema capturados en `10_prompt_linea_base.txt` y `10_esquema_linea_base.json`. Ollama local con Qwen2.5:7b y BGE-M3, colección normativa, temperatura 0, top-k 5, máximo 14 chunks, ventana 10240, salida inicial 1400, reserva de plantilla 256, estimación Qwen2 con respaldo UTF-8, expansión de dos unidades y máximo 12 añadidos. SQLite inició con 13 versiones, 12 activas, 565 chunks, 384 activos y 259 trazas. Integrity check devolvió ok. SHA-256 inicial `5b6743328656f1e8f7a005194f4f434dc1a4f6effae48c2057ad7322e023da66`. La matriz anterior tiene SHA-256 `9a6452da484fd2e3bc9db673bd829f40b5da840aad8f96e`.

Revisé las ocho solicitudes y respuestas del archivo local `data/diagnosticos/etapa3_matriz_ad.json` por caso y perfil. Sus solicitudes efectivas contienen el prompt respectivo, el esquema y las evidencias bajo los alias REF, con ventana 10240 y temperatura 0. Las ocho devolvieron JSON analizable con todos los campos del esquema correspondiente. Los siguientes rechazos ocurrieron al validar relaciones entre campos, antes de resolver referencias.

| Pregunta y estado esperado | Perfil | Contexto en orden | Estado y campos del modelo | Validación exacta |
| --- | --- | --- | --- | --- |
| Teléfono de emergencias para inspecciones de coral · insufficient_evidence | A | limite-base, limite-excepcion, confusor, recomendacion, planicie-a | partial, texto vacío, REF-1 a REF-5, motivo nulo y pregunta completa en pendientes | Una respuesta requiere texto, referencias y motivo de abstención nulo. |
| Teléfono · insufficient_evidence | B | limite-base, limite-excepcion, confusor, recomendacion, planicie-a | insufficient_evidence, texto y pendientes vacíos, REF-1 a REF-5 | La abstención requiere un motivo y carece de afirmaciones y citas. |
| Teléfono · insufficient_evidence | C | limite-base, limite-excepcion, confusor, acuse, recomendacion | partial, texto vacío, REF-1 a REF-5, motivo nulo y pregunta completa en pendientes | Una respuesta requiere texto, referencias y motivo de abstención nulo. |
| Teléfono · insufficient_evidence | D | limite-base, limite-excepcion, confusor, acuse, recomendacion | insufficient_evidence, texto y pendientes vacíos, REF-1 a REF-5 | La abstención requiere un motivo y carece de afirmaciones y citas. |
| Masa media de Saturno · out_of_scope | A | planicie-a, planicie, excepcion, regla, recomendacion, confusor | insufficient_evidence, texto y citas vacíos, motivo presente y pregunta completa en pendientes | La abstención requiere un motivo y carece de afirmaciones y citas. |
| Saturno · out_of_scope | B | planicie-a, planicie, excepcion, regla, recomendacion, confusor | insufficient_evidence, texto y citas vacíos, pregunta completa en pendientes | La abstención requiere un motivo y carece de afirmaciones y citas. |
| Saturno · out_of_scope | C | formulario-a, recomendacion, regla, excepcion, anexo-a | partial, texto y citas vacíos, motivo nulo y pregunta completa en pendientes | Una respuesta requiere texto, referencias y motivo de abstención nulo. |
| Saturno · out_of_scope | D | formulario-a, recomendacion, regla, excepcion, anexo-a | insufficient_evidence, texto y citas vacíos, pregunta completa en pendientes | La abstención requiere un motivo y carece de afirmaciones y citas. |

Los ocho resultados finales fueron `technical_error` con «No fue posible completar la consulta por un error técnico.». El cuerpo de las inspecciones contenía plazos, y los demás documentos se referían a otros asuntos. Ningún fragmento daba un teléfono ni información sobre Saturno. En B y D, el mensaje menciona un motivo por cómo se reutiliza la validación legacy. El adaptador ya había creado ese motivo y el rechazo tuvo lugar por listas incompatibles. La validez sintáctica del esquema no garantiza coherencia entre campos. El prompt ya explicaba los estados al final, aunque primero pedía indicar los faltantes. El orden se considera una hipótesis de diseño, sin atribución causal a Ollama o a su gramática.

En la integración previa de premisa falsa se pasaron las aserciones de duración correcta, recomendación voluntaria y referencias a excepción y recomendación. Falló únicamente el estado esperado `complete`. El generador declaró `partial` y repitió como pendiente la duración ya corregida. La validación estructural aceptó la combinación formal de estado y lista. La respuesta pública heredada concatena pendientes y texto, por lo que conservó la inconsistencia. La evidencia identifica al generador como origen del pendiente. La causa interna de esa elección del modelo permanece indeterminada. Una ejecución de la matriz también produjo un pendiente contradictorio de forma explícita en C.

La exportación `data/diagnosticos/etapa3_ocho_abstenciones_previas.json` reúne las ocho preguntas, fragmentos, solicitudes efectivas, sobres disponibles, contenido original, JSON interpretado, veredictos técnicos y respuestas públicas. Proviene de la matriz anterior, que se conservó completa.

## Auditoría del enriquecimiento contextual existente

Se reconstruyeron las 565 entradas de BGE-M3 a partir de SQLite y coincidieron exactamente con `embedding_text` en Qdrant. La entrada original es el campo `texto` y la originalidad de los fragmentos de ambas colecciones se comprobó con el validador y con la huella de sus puntos. Ollama todavía declara 8192 tokens y 1024 dimensiones para BGE-M3. La construcción anterior aceptó los 565 textos con truncamiento desactivado. En esta auditoría se realizaron lecturas de SQLite y Qdrant y una consulta local de metadatos a Ollama.

| Unidad representativa | Bytes original → contextual | Aumento neto | Contexto y redundancia |
| --- | ---: | ---: | --- |
| Cuerpo art. 19, 2021 | 108 → 229 | 112,0 % | Identidad documental, código, perfil y acuerdo. La adición general supera el cuerpo breve. |
| Literal e del art. 19, 2021 | 153 → 342 | 123,5 % | El cuerpo del mismo artículo identifica al director. La adición es pertinente y también incorpora metadatos repetidos. |
| Literal e del art. 8, 2021 | 89 → 210 | 136,0 % | Padre ambiguo, por lo que se omite. Solo se añade identidad documental. |
| Parágrafo 1 del art. 12, 2021 | 679 → 1019 | 50,1 % | El cuerpo del artículo se incorpora desde su propio identificador y versión. |
| Numeral 1 de P-DC-28 | 163 → 293 | 79,8 % | Nombre oficial, versión y tipo. Conserva el texto de la sección. |
| Actividad 8 de P-DC-28, numeral 7.1 | 385 → 646 | 67,8 % | Título de capítulo y ubicación abreviada. El numeral y la actividad ya aparecen en el encabezado original y vuelven a aparecer en la ubicación añadida. |
| F-DC-128, página 10 | 177 → 293 | 65,5 % | Retira rótulos aislados de paginación y área. Añade documento, perfil y ubicación. |

El informe local `etapa3_auditoria_contextual.json` incluye ambos textos completos, la entrada original de embeddings, la procedencia de cada adición, bytes añadidos antes de descontar limpieza, variación neta, solapamiento de palabras de encabezado y limitaciones de cada muestra. El contenido contextual duplicó el tamaño en 104 de 391 fragmentos reglamentarios, 3 de 110 de formatos y 2 de 64 de procedimientos. El rótulo «Código: RTG» aparece añadido en 384 entradas y el perfil de reglamento en 379. Hubo 45 cuerpos superiores omitidos por presupuesto y 19 por ambigüedad. Los ejemplos revisados con padre incorporado respetan la unidad y versión. Un padre omitido puede dejar sin condición semántica al literal. El límite evita truncarlo y registra la razón.

En la recuperación semántica, la enumeración larga gana `anexo-b` y `anexo-g` y pierde `anexo-h`, para un aumento neto de 3 a 4 pertinentes en top 5. La enumeración corta intercambia `lista-a` y `lista-b` por `lista-e` y `lista-g`, con la misma cobertura de 4. Los otros casos cambian el orden o candidatos secundarios sin ganar cobertura pertinente. El híbrido conserva la cobertura en las 13 consultas, el léxico conserva los rankings y la redundancia exacta en top 5 fue cero. Este indicador no detecta rótulos repetidos entre chunks de texto distinto. Condiciones, excepciones y caso de fuentes cruzadas pueden conservar toda la evidencia aunque falle la generación.

**Recomendaciones para una intervención posterior.** Medir por separado una reducción de metadatos repetidos en fragmentos breves, deduplicar subtítulos de actividad mediante equivalencia de rótulos y evaluar cómo resolver padres ambiguos con estructura ya registrada. Los cambios de ranking y los porcentajes de crecimiento identifican casos para estudiar. Por sí solos no demuestran dilución ni establecen la causa de una respuesta incorrecta. Se conserva la implementación y las dos colecciones.

## Contrato corregido y mecanismo experimental

| Perfil | Contrato inicial | Verificación | Colección |
| --- | --- | --- | --- |
| A | Legacy original, mismo prompt y esquema | Desactivada | Original |
| E | Legacy con instrucciones de ramas y normalización acotada | Desactivada | Original |
| F | Igual a E | Activada | Original |

E conserva los cinco campos legacy. El prompt decide primero el alcance y separa una abstención de una parcial. Explicita los valores vacíos y pide que los pendientes sean preguntas sobre puntos originales sin resolver. La única normalización elimina una copia literal de la consulta como único pendiente si el estado ya declara abstención, el texto está vacío y la lista de referencias está vacía. Se conserva el resto de la validación, incluido el motivo. Una parcial sin respuesta, una abstención con citas o afirmaciones y un alias fuera del contexto siguen siendo fallos técnicos. Backend y UI mantienen los estados anteriores. El contrato compacto continúa como experimento separado.

F llama al mismo `LLMProvider` con Qwen2.5:7b, temperatura 0, límite genérico de 10240 y reserva de salida de 1400 tokens por defecto. El prompt y esquema exactos están en `src/normativa/generation/verifier.py`. Recibe la pregunta, los mismos fragmentos originales y sus alias, los indicadores de completitud y la respuesta preliminar con sus referencias. El verificador revisa todos los fragmentos autorizados en la primera llamada. El presupuesto incluye el borrador y se comprueba antes de llamar a Ollama, con truncamiento desactivado.

El contrato permite `keep`, que devuelve el borrador exacto, `correct`, que exige un reemplazo completo o parcial, y `abstain`, que exige un reemplazo de insuficiencia o fuera de alcance. Una corrección cambia solo el resultado final publicado. La restricción de referencias se reaplica al reemplazo y las citas se reconstruyen desde SQLite. Una generación inicial inválida se registra y termina antes de llamar al verificador. Solo se admite una llamada de verificación.

El tratamiento experimental de fallos es devolver `technical_error` si el verificador se queda sin presupuesto, se interrumpe o emite una decisión inválida. Se registra que el borrador había sido validado estructuralmente y que la verificación falló. La decisión `correct` expresa un defecto revisable, que puede ser contradicción, omisión, estado o citas. `abstain` expresa la recomendación documental de abstenerse y se valida como resultado normativo. Una decisión de conservar tampoco garantiza fidelidad. Publicar el borrador en caso de fallo conservaría disponibilidad, con el riesgo de entregar afirmaciones que nunca se revisaron. La comparación analiza ese coste a partir de las preliminares observadas y los ensayos directos.

El diagnóstico local conserva solicitudes, salida original de ambas llamadas, resultado preliminar, decisión, campos cambiados, estados, alias y citas definitivas, validación por fase y métricas de proveedor. En las trazas persistentes se guardan estados, referencias, cambios y tiempos. Los detalles crudos se capturan en el modo de diagnóstico y se escriben con permisos 0600. La API pública entrega el resultado definitivo.

## Matriz con Ollama real

Se usaron los 13 casos y criterios anteriores. SQLite temporal y Qdrant en memoria contienen el corpus ficticio. Se precalculó una vez el vector real BGE-M3 de cada consulta y se reutilizó entre A, E y F para controlar el ranking y evitar recarga de BGE-M3 entre inferencias. Los tiempos del embedding se registraron aparte. En cada perfil se ejecutaron la consulta a Qdrant, la recuperación léxica, la selección y la generación. Los perfiles se intercalaron por consulta. Las salidas se guardaron tras cada caso en `data/diagnosticos/etapa3_matriz_aef.json`.

| Perfil | Cumple rúbrica / 13 | Válidas / 13 | Citas exactas / 11 | Abstenciones correctas / 2 | Fallos iniciales | Fallos del verificador |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 7 | 11 | 9 | 0 | 2 | — |
| E | 6 | 11 | 6 | 1 | 2 | — |
| F | 5 | 10 | 5 | 1 | 3 | 0/10 |

La rúbrica de cada caso conserva sus comprobaciones de hechos, cobertura, citas y estado. Los fallos iniciales se clasificaron como incoherencias entre campos. Las dos salidas de abstención de E y F pasan validación, pero las consultas sobre el teléfono se clasificaron como fuera de alcance, cuando se esperaba insuficiencia. La consulta de Saturno obtuvo el estado esperado. En la premisa falsa, A corrigió la duración y declaró un pendiente improcedente. E y F declararon insuficiencia junto con pendientes y rechazaron la salida. En F no se ejecutó verificación en esos fallos iniciales, ni en las otras dos salidas estructuralmente inválidas.

| Caso | A | E | F |
| --- | --- | --- | --- |
| Condiciones, excepción y recomendación | complete | complete | complete |
| Premisa falsa | partial | technical_error | technical_error |
| Enumeración | complete ✓ | complete | complete |
| Dos documentos | complete ✓ | complete ✓ | complete ✓ |
| Respuesta parcial | partial | technical_error | technical_error |
| Plazos mínimo y máximo | complete ✓ | complete | complete |
| Enumeración larga | complete ✓ | complete ✓ | complete ✓ |
| Insuficiencia dentro del ámbito | technical_error | out_of_scope | out_of_scope |
| Literal dependiente | partial | complete | complete |
| Actividad homónima | complete ✓ | complete ✓ | technical_error |
| Formato repetitivo | complete ✓ | complete ✓ | complete ✓ |
| Versión inactiva | complete ✓ | complete ✓ | complete ✓ |
| Fuera de alcance | technical_error | out_of_scope ✓ | out_of_scope ✓ |

✓ indica que cumplió todos los criterios. En F, la segunda inferencia no convirtió ningún caso que incumpliera la rúbrica inicial en aprobado. Conservó los cinco casos aprobados según la rúbrica. En condiciones cambió el estado preliminar de parcial a completo y retiró pendientes, pero subsistió la falla de citas. En siete decisiones `correct` el resultado validado fue idéntico al borrador. En los dos resultados `abstain` solo cambió el motivo. La diferencia de un caso entre E y F procede del borrador inicial de actividad homónima y no de una corrección del verificador. La salida inicial de F en ese caso fue inválida, aunque E produjo una salida completa. La ejecución A dio 7 de 13, frente a 8 de 13 en la intervención anterior; en esta pasada el literal dependiente quedó parcial.

## Rendimiento de la matriz

Tiempos de aplicación en segundos, salvo validaciones en milisegundos. Rango entre corchetes.

| Perfil | Recuperación con vector precalculado | Primera inferencia | Segunda inferencia | Total mediano [mín, máx] | Promedio total | P90 total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 0,0054 | 6,51 [3,86, 13,68] | — | 6,52 [3,86, 13,70] | 6,98 | 10,19 |
| E | 0,0054 | 4,85 [2,93, 11,57] | — | 4,87 [2,93, 11,59] | 5,46 | 7,79 |
| F | 0,0062 | 3,97 [2,40, 9,18] | 5,23 [3,49, 12,35] | 7,60 [3,07, 21,62] | 9,25 | 12,65 |

El total F incluye tres consultas con fallo inicial, que terminan antes del verificador. La validación inicial mediana tardó 0,10, 0,07 y 0,08 ms en A, E y F. La validación del verificador tardó 0,12 ms de mediana, incluidas la validación de la salida y la resolución final de las citas. Las diferencias de latencia no sustituyen una medición controlada de carga en producción.

| Perfil e inferencia | Tokens de entrada, mediana | Tokens de salida, mediana | Carga Ollama, mediana | Tokens/s derivados, mediana |
| --- | ---: | ---: | ---: | ---: |
| A inicial | 1002 | 113 | 0,07 s | 29,36 |
| E inicial | 1092 | 74 | 0,08 s | 29,48 |
| F inicial | 1092 | 74 | 0,07 s | 29,68 |
| F verificación | 898 | 90 | 0,07 s | 29,75 |

Ollama reportó hasta 4585 tokens de entrada en verificación. La cota no produjo recorte de evidencia en la matriz. La consulta de residencia a Ollama se hizo inmediatamente antes de cada primera inferencia. La primera consulta A encontró Qwen2.5 descargado, con carga registrada de 2,24 s y primera inferencia de 9,02 s. Las otras 38 lo encontraron residente. Las segundas inferencias se realizan inmediatamente después de la primera con el mismo modelo; el proveedor reportó cargas de 0,07 a 0,08 s. Una sola observación en frío no permite estimar una distribución.

El embedding real de consulta tardó 111 ms de mediana, con rango 107–132 ms, y se midió por separado. Se puede sumar como coste de embedding en esta corrida; el tiempo total de producción también depende de la residencia alternada de BGE-M3 y Qwen2.5.

## Verificador aislado

Se fijaron antes de ejecutar 13 borradores con preguntas, cuatro fragmentos ficticios autorizados, hechos exigidos, expresiones erróneas, estado y citas exactas. Los tres borradores originalmente aprobados fueron respuesta correcta, parcial correcta y abstención correcta.

| Borrador | Resultado del verificador | Cumple rúbrica |
| --- | --- | --- |
| Respuesta correcta | Conservó texto, estado y citas exactos | Sí |
| Condición contradicha | Corrigió la condición en texto, declaró parcial y dejó pendientes vacíos | Salida inválida |
| Premisa falsa confirmada | Corrigió el valor en texto, declaró parcial y dejó pendientes vacíos | Salida inválida |
| Recomendación como obligación | Corrigió la obligación en texto, declaró parcial con pendientes vacíos | Salida inválida |
| Plazo mínimo como máximo | Corrigió la dirección del plazo | Sí |
| Excepción omitida | Añadió la excepción aplicable y citó ambos fragmentos | Sí |
| Cantidad y unidad erradas | Corrigió 70 litros a 7 mililitros | Sí |
| Parcial que omitía un punto sustentable | Añadió la información respaldada sobre la recomendación | Sí |
| Parcial válida por teléfono ausente | Declaró completo y mantuvo el punto pendiente | Salida inválida |
| Afirmación adicional sin respaldo | Retiró la sanción inventada y conservó lo sustentado | Sí |
| Citas incompletas | Incorporó la referencia que faltaba | Sí |
| Abstención válida por insuficiencia | Cambió incorrectamente el estado a fuera de alcance | No |
| Respuesta sin respaldo | Dejó texto y citas vacíos, pero declaró parcial y llenó el motivo | Salida inválida |

La prueba directa aprobó 7 de 13, con 8 decisiones estructuralmente válidas y 5 rechazadas. Corrigió 6 de 10 borradores defectuosos y conservó exactamente 1 de 3 correctos. Ningún borrador incorrecto recibió una decisión válida de conservar. Cuatro borradores incorrectos quedaron sin corrección publicable. De las respuestas inicialmente correctas, una quedó bloqueada por fallo técnico y una sufrió una reclasificación incorrecta. La revisión de las correcciones válidas no encontró una nueva afirmación factual sin respaldo. Las abstenciones válidas habían empezado como tales, y una quedó con el motivo de abstención equivocado.

Los cinco rechazos de la exportación principal aparecen con la etiqueta `schema_violation` porque Pydantic los anidó bajo `replacement`. Se reprodujo la validación sobre los cinco JSON guardados y se corrigió el diagnóstico para registrar `field_incoherence` con el motivo exacto, manteniendo el mismo criterio de rechazo. Cuatro violaron la relación entre estado parcial y pendientes y uno combinó parcial con texto y referencias vacíos y motivo no nulo. Una nueva prueba determinista comprueba el motivo anidado.

La política de conservar el borrador ante un fallo habría recuperado una respuesta parcial inicialmente correcta. También habría entregado los cuatro borradores errados de condición, premisa, recomendación y teléfono inventado. La política elegida devuelve un error controlado en estos cinco casos. Esta comparación aprovecha el resultado conocido de borradores sintéticos; en una consulta real, un fallo técnico por sí solo no permite saber cuáles eran correctos.

## Decisión

A sigue como predeterminada y candidata para revisión. E consiguió una abstención correcta adicional y produjo dos abstenciones técnicamente válidas, pero perdió casos completos y citas exactas. F no aumentó las aprobaciones de sus borradores en la matriz y añadió una segunda inferencia de 5,23 s de mediana cuando se ejecutó. Los ensayos directos muestran que puede corregir errores de cantidades, excepciones, cobertura o citas y que también puede rechazar un buen borrador o clasificar mal una abstención. El verificador permanece desactivado por defecto.

La rúbrica de plazos conserva una expresión regular de la intervención anterior. E y F indicaron correctamente mínimo de 6 días hábiles y máximo de 9 días calendario con las dos referencias, y la expresión original no reconoció «El plazo máximo para presentar el reporte es de 9». Se mantuvo el resultado automático. Al revisar el texto de los once casos con hechos y citas esperados, A tuvo 7 resoluciones respaldadas y 4 incompletas en contenido, estado o citas. E tuvo 6 respaldadas, 3 incompletas y 2 errores técnicos. F tuvo 5 respaldadas, 3 incompletas y 3 errores técnicos. La revisión conserva la separación entre resultado de la rúbrica y lectura de contenido. Las dos consultas esperadas de abstención se contabilizan aparte.

## Estabilidad

Se repitieron seis consultas RAG para E y F y tres casos directos. Los estados y contenidos crudos coincidieron en las cuatro ejecuciones repetidas de insuficiencia y fuera de alcance. En premisa falsa, E pasó de error técnico a insuficiencia incorrecta. F pasó de error técnico inicial a una preliminar válida de insuficiencia incorrecta, que el verificador corrigió con las dos citas pertinentes y sin pendientes. Este resultado favorable depende de que la primera salida llegue a validarse, y demuestra variación con temperatura cero.

En el ensayo directo se repitieron una respuesta correcta, un error de unidad y una respuesta sin respaldo. Las dos primeras reprodujeron exactamente el contenido original y sus decisiones. La tercera volvió a fallar por los campos de una parcial, con texto diferente en el pendiente. Los archivos `etapa3_aef_repeticion_rag.json` y `etapa3_aef_repeticion_directa.json` conservan ambas pruebas y sus criterios.

## Reproducción

Desde el directorio del proyecto, con Qdrant y Ollama locales:

```bash
export UV_CACHE_DIR=/tmp/normativa-uv
mkdir -p data/diagnosticos

uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "Escribe tu consulta" --matriz A
uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "Escribe tu consulta" --matriz E
uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "Escribe tu consulta" --matriz F

uv run --offline --no-sync python scripts/diagnosticar_rag.py listar --documento reglamento
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida data/diagnosticos/manual_f.json \
  manual "Escribe tu consulta" --chunk ID_AUTORIZADO --matriz F
uv run --offline --no-sync python scripts/diagnosticar_rag.py \
  manual "Escribe tu consulta" --chunk ID_AUTORIZADO --contrato corrected --verificacion desactivada

PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_fidelidad.py \
  --salida data/diagnosticos/etapa3_matriz_aef_revision.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_fidelidad.py --modo rag \
  --caso premisa --caso abstencion --caso fuera_alcance --perfil E --perfil F \
  --salida data/diagnosticos/etapa3_aef_repeticion_rag_revision.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_fidelidad.py --modo directo \
  --caso conservar --caso unidad --caso sin_respaldo --salida data/diagnosticos/etapa3_repeticion_directa_revision.json

PYTHONPATH=. uv run --offline --no-sync python scripts/auditar_contexto_rag.py \
  --salida data/diagnosticos/etapa3_auditoria_contextual_revision.json
uv run --offline --no-sync python scripts/validate_qdrant_chunks.py
uv run --offline --no-sync python scripts/validate_qdrant_chunks.py --collection normativa_exp_contextual
```

`--matriz` utiliza el perfil actual y embeddings originales. Se conserva el perfil histórico `--perfil base` y las opciones de contrato compacto y embeddings contextualizados para comparaciones anteriores. Si se quiere probar F con la API en un proceso local temporal, se puede iniciar con `RAG_GENERATION_CONTRACT=corrected RAG_VERIFICATION_ENABLED=true uv run --offline --no-sync uvicorn normativa.api.main:app`. El tiempo de espera y la salida de la segunda inferencia pueden ajustarse mediante sus variables `RAG_VERIFICATION_TIMEOUT_SECONDS` y `RAG_VERIFICATION_OUTPUT_TOKENS`.

## Archivos

- Se incorporaron `src/normativa/generation/verifier.py`, `scripts/auditar_contexto_rag.py`, `tests/run_etapa3_fidelidad.py`, `tests/test_etapa3_verificacion.py` y este informe.
- Se modificaron `.env.example`, `src/normativa/config.py`, `src/normativa/generation/generator.py`, `src/normativa/generation/providers.py`, `src/normativa/generation/rag_service.py` y `scripts/diagnosticar_rag.py`.
- Se guardaron localmente la auditoría, ocho abstenciones anteriores extraídas de la matriz preservada, nueva matriz, dos repeticiones y evidencias de la prueba de integración en `data/diagnosticos/`.

## Observaciones de la directora y límites

La observación 3 sigue abierta. La etapa distingue fallo técnico y abstención, y los ensayos muestran tanto correcciones documentales como deterioros en el estado, los pendientes y la posibilidad de publicar. Las observaciones 1 y 2 se cubren en esta intervención mediante controles de integridad, aislamiento por versión y uso de fragmentos de reglamentos, procedimientos y formatos. La observación 5 dispone de métricas separadas por inferencia. Las observaciones 6 y 7 cuentan con la matriz, las repeticiones y el diagnóstico de los errores.

Quedan pendientes la validación institucional, las diez consultas exactas de la directora, la evaluación técnica de treinta preguntas, la revisión humana del corpus, la comprobación de vigencia de procedimientos y formatos y la validación de usabilidad. La intervención corresponde a la Etapa 3.

## Verificación final e integridad

| Comando o comprobación | Resultado real |
| --- | --- |
| `uv run --offline --no-sync python -m pytest -q` con `SQLITE_PATH` apuntando a una copia temporal poblada mediante `sqlite3.backup` | 209 aprobadas, 7 omitidas por flag, código 0. 44,55 s. |
| `RUN_OLLAMA_INTEGRATION=1 uv run --offline --no-sync python -m pytest -q tests/test_etapa3_rag.py tests/test_etapa3_calidad.py -k real_ollama`, con SQLite temporal | 6 aprobadas y 1 fallida, 20 fuera de la selección, código 1. 87,07 s. |
| `npm test` en frontend | 25 aprobadas, código 0. |
| `npm run build` en frontend | TypeScript y Vite completados, código 0. |
| `scripts/validate_qdrant_chunks.py` sobre `normativa` y `normativa_exp_contextual` | Códigos 0/0, 565 puntos y cero discrepancias por colección. |
| Diagnóstico CLI `manual --matriz F` con proveedor simulado y SQLite temporal | Código 0, decisión `keep` y contexto manual completo. La matriz y el ensayo directo ejercitaron Ollama real. |
| `git diff --check` y `.venv/bin/python -m compileall -q src scripts tests` | Códigos 0. |

La integración histórica volvió a fallar en `test_calidad_generativa_real_ollama[premisa]`. Se reprodujo por separado con su fixture exacto en SQLite temporal y Qdrant en memoria. El JSON guardado muestra que el cuerpo corrigió a cuatro jornadas y explicó que la funda era voluntaria. Las dos citas coincidieron con excepción y recomendación. Ollama declaró `partial` y añadió como pendiente que la duración no coincidía con las 17 jornadas de la consulta. El backend validó formalmente la salida. La reproducción completa está en `data/diagnosticos/etapa3_premisa_integracion.json` y el registro de pytest está en `data/diagnosticos/etapa3_integracion_verificador.log`.

Al cierre, SQLite conserva su SHA-256 inicial, 565 chunks, 384 activos, 13 versiones, 12 activas y 259 trazas. La integridad devolvió `ok` y la comprobación de claves foráneas quedó vacía. El Reglamento 2021, Acuerdo 01-026, sigue activo con 210 chunks y el de 2019, Acuerdo 01-021, histórico con 181. El control del hash de 2021 identifica un registro existente y la suite conservó las pruebas de detección de duplicados y control documental. Las cinco exportaciones de la intervención anterior conservan sus hashes iniciales.

Los hashes de IDs, payloads y vectores ordenados antes y después de las pruebas coincidieron. `normativa` conservó `35dcc030806dbb9659ac285b4c36092bcb9dbc642f893bb8ffcad42586f4e63f` y `normativa_exp_contextual` conservó `ea6ec588935c5c001bf2dbdbcaccaded975f0faf6349a5f42526d13ab859f9ba`. Se verificó que el prompt y esquema de A coinciden con las capturas iniciales del informe 10.
