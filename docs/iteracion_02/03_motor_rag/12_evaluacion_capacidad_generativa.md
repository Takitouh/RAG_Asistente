# Etapa 3 · Evaluación de capacidad generativa local

## Línea base y alcance

Git partió de `ddc0801` con las intervenciones 10 y 11 presentes en el árbol de trabajo. Se revisaron sus informes, el diagnóstico, las capturas anteriores, los contratos legacy y corregido, la validación de referencias y el estimador BPE. La aplicación conserva Qwen2.5:7b, Thinking predeterminado, una inferencia, contrato legacy, BGE-M3 y la colección `normativa`. Configuración inicial efectiva de top-k 5, máximo 14 fragmentos, expansión de 2 unidades con hasta 12 añadidos, ventana de 10240, salida de 1400, reserva de plantilla de 256, timeout de 120 s y temperatura 0. Se mantuvo esta política salvo el ensayo de presupuesto expresamente separado si fue necesario.

SQLite inició con 565 chunks, 384 activos, 13 versiones, 12 activas y 259 trazas. Los experimentos sintéticos usan un SQLite temporal con 39 chunks ficticios. La recuperación automática usa Qdrant en memoria con vectores BGE-M3 del texto original. Las suites que necesitan el corpus real leen una copia SQLite poblada y verifican sus conteos antes de comenzar. La dimensión vectorial, la política de recuperación y las reglas de autorización conservan los valores de producción.

## Modelos y equipo

Ollama local 0.24.0 confirmó ambos modelos instalados. Qwen2.5:7b declara 7,6B parámetros y contexto nativo de 32768. Qwen3:8b declara 8,2B y contexto de 40960. Ambos están cuantizados Q4_K_M y declaran pretokenizador Qwen2. La ventana efectiva de las solicitudes fue 10240. Qwen3 tiene parámetros de muestreo empaquetados; el benchmark fija temperatura 0 en ambos y registra la configuración del modelo sin editarla. El equipo inició con 23 GiB de RAM, unos 8,8 GiB disponibles y RTX 4050 Laptop GPU con 6141 MiB de VRAM, 4 MiB ocupados. El JSON de hardware registra además una muestra tomada durante la ejecución.

La capacidad Thinking se consulta por `/api/show` antes de enviar `think` cuando se solicita explícitamente. Qwen2.5 no declara esa capacidad. En modo predeterminado se omite el parámetro. Qwen3 acepta `think:false` o `think:true`. El diagnóstico registra la capacidad, el valor enviado, si hubo respuesta del proveedor, motivo de terminación y presencia de razonamiento como booleano. El campo nativo de razonamiento y los bloques etiquetados se retiran antes de capturar contenido. Ollama entrega el campo eval_count; las mediciones no separan tokens de razonamiento y respuesta cuando el servidor solo da el total.

## Metodología

| Perfil | Modelo | Thinking | Contrato |
| --- | --- | --- | --- |
| G1 | Qwen2.5:7b | Predeterminado, parámetro omitido | Legacy |
| G2 | Qwen3:8b | Desactivado explícitamente | Legacy |
| G3 | Qwen3:8b | Activado explícitamente | Legacy |
| G4 | Qwen3:8b | Predeterminado, parámetro omitido | Legacy, solo contraste de comportamiento |

La prueba manual fija ocho preguntas ficticias, sus fuentes y orden, y comprueba IDs, alias y texto efectivamente enviados. Se incluyen condiciones y excepciones, premisa falsa, mínimos y máximos, fuentes cruzadas, enumeración, parcial, insuficiencia y fuera de alcance. La comparación natural modifica únicamente las instrucciones de formato y omite el esquema de Ollama. Usa los mismos casos, fragmentos y reglas de fondo; es un diagnóstico local sin validación pública y sin escrituras de trazas. La revisión directa de texto natural comprueba hechos y citas pertinentes, distingue una paráfrasis correcta de una contradicción y marca pendientes que ya se resolvieron o que no pertenecen a la pregunta.

La rúbrica automática de las trece preguntas se conservó íntegra. En los JSON se distinguen el resultado publicado, la validez técnica y el contenido disponible del modelo. Revisar el contenido crudo de una respuesta rechazada sirve para diagnosticar capacidad semántica. La calificación oficial del ensayo mantiene el rechazo.

Las series se agrupan por perfil para reducir recargas. Se consulta `/api/ps` antes y después de cada llamada. El porcentaje GPU se calcula con memoria que Ollama reporta para el modelo residente y describe asignación del modelo, no utilización instantánea. Los tiempos de respuesta incluyen errores, y se presentan por separado carga, procesamiento de entrada y decodificación cuando Ollama devuelve las métricas. Para la serie RAG se conserva la consulta real de embeddings de cada pregunta. Esa etapa puede cambiar la residencia entre BGE-M3 y el generador incluso si las consultas se agrupan por perfil.

## Comparación manual estructurada

| Caso | G1 | G2 | G3 | G4 |
| --- | --- | --- | --- | --- |
| Condiciones, grupos y recomendación | complete ✓ | partial | complete ✓ | — |
| Premisa falsa | partial | partial | technical_error | technical_error |
| Mínimo y máximo | complete | partial | technical_error | technical_error |
| Dos documentos | complete ✓ | complete ✓ | complete ✓ | — |
| Enumeración | complete ✓ | technical_error | complete ✓ | — |
| Respuesta parcial | partial ✓ | partial ✓ | technical_error | — |
| Evidencia insuficiente | technical_error | technical_error | partial | — |
| Fuera de alcance | technical_error | technical_error | partial | — |

✓ indica que pasó la rúbrica original. G1 aprobó 4/8, G2 2/8 y G3 3/8. Todos los perfiles obtuvieron cero abstenciones correctas en este tramo. Los 26 casos devolvieron JSON procesable y terminaron con `stop`. G1 tuvo dos incoherencias, G2 tres incoherencias y G3 una incoherencia y dos usos de alias en la prosa. G4 reprodujo byte por byte los dos contenidos de G3 y sus respectivos rechazos. Los dos G4 omitieron `think` y presentaron razonamiento nativo según el indicador, igual que G3. G2 envió `think:false` y el indicador fue negativo. La equivalencia G3/G4 se observó en esas dos consultas.

La premisa de G1 y G2 muestra una interpretación sustantiva correcta de la duración y la recomendación. El pendiente declarado era improcedente. En G3/G4, el texto también aportó los dos hechos correctos, y añadió la pregunta resuelta como pendiente y un alias incorporado en la prosa fuera del formato autorizado. El mínimo y máximo crudos de G3/G4 aparecen correctos y citados, pero se declararon parciales con la lista de pendientes vacía. En G2, la enumeración rechazó la misma incompatibilidad de estado, aunque contenía los siete elementos. La respuesta parcial de G3 cumplía los criterios de contenido y citas, pero el alias aparecía tras «según» en la prosa. Son salidas útiles para detectar capacidad de interpretación. El contrato original conserva sus rechazos.

Las dos abstenciones fueron un problema de clasificación y coherencia. G1 eligió insuficiencia para ambas y añadió citas o pendientes incompatibles. G2 etiquetó ambas como parciales e introdujo un motivo que solo corresponde a abstención. G3 reconoció que faltaban datos, pero presentó ambos casos como parciales con citas autorizadas que no respaldaban una respuesta al punto consultado. Que las referencias existan solo acredita su resolución dentro del contexto.

| Perfil | Mediana manual y rango | Primera llamada y residencia |
| --- | --- | --- |
| G1 | 6,13 s [5,12–10,43] | La primera tardó 10,43 s y el modelo no estaba residente. |
| G2 | 6,56 s [4,55–15,54] | La primera tardó 15,54 s y Qwen2.5 era el modelo residente. |
| G3 | 20,36 s [16,02–36,58] | Qwen3 permaneció residente. |
| G4 | 23,88 s [20,13–27,62] | Qwen3 permaneció residente. |

En Qwen2.5, Ollama reportó 5,28 GB de VRAM sobre 5,73 GB asignados, alrededor de 92,2 % en GPU. En Qwen3 fueron 5,35 GB sobre 6,90 GB, cerca de 77,6 %, con el resto fuera de VRAM. La razón se deriva de `size_vram/size`. El mayor tiempo con Thinking se observa incluso con el modelo residente. `eval_count` y `eval_duration` se reportan tal como los devolvió Ollama. Con Thinking, su tiempo total es considerablemente mayor a la suma de carga, evaluación de entrada y evaluación de salida informadas. Estos datos no permiten atribuir ese residuo a un número exacto de tokens internos.

## Interpretación en texto natural

La revisión directa aplicó los cuatro criterios fijados antes de esta fase. Se verificó que los doce mensajes de usuario, incluida la evidencia y los alias, coinciden byte por byte con los ensayos estructurados correspondientes. Los doce terminaron con salida final y sin validador JSON.

| Caso | G1 | G2 | G3 |
| --- | --- | --- | --- |
| Premisa falsa | Hechos y citas correctos | Hechos y citas correctos | Hechos y citas correctos |
| Mínimo y máximo | Cifras correctas, contradicción al negar excepciones | Hechos y citas correctos | Hechos y citas correctos |
| Insuficiencia | Reconoce la ausencia, añade citas y comentarios improcedentes | Insuficiencia correcta | Insuficiencia correcta, con citas innecesarias |
| Enumeración | Completa y trazable | Completa y trazable | Completa y trazable |

Con contenido y citas conjuntamente correctos, G1 obtuvo 2/4, G2 4/4 y G3 3/4. Al separar el contenido de la citación, G3 interpretó los cuatro casos. G2 enumeró y corrigió la premisa con los mismos fragmentos que habían provocado un fallo estructural o un estado incorrecto. En cambio, G1 afirmó en formato natural que no había excepciones, después de enunciar el mínimo de la excepción. Hay fallos de interpretación incluso sin esquema. La prueba natural no es una alternativa de publicación y los cuatro casos no estiman el desempeño global.

Los rangos de tiempo total en texto natural fueron 5,14–8,24 s para G1, 2,41–11,33 s para G2 y 18,95–37,59 s para G3. Las medianas fueron 7,19 s, 6,89 s y 25,72 s, respectivamente.

Se seleccionaron G1 como control y G3 como alternativa Qwen3 para el RAG completo. G3 superó a G2 en la rúbrica manual aplicada al contrato de producción y corrigió hechos difíciles aun cuando el formato no fue publicable. El resultado natural de G2 es señal de capacidad bajo otro formato. Su 2/8 estructurado motivó acotar la evaluación RAG al perfil de Qwen3 con mejor desempeño bajo el contrato vigente.

## Evaluación RAG de trece consultas

| Caso | G1 | G3 |
| --- | --- | --- |
| Condiciones, grupos y recomendación | complete | complete ✓ |
| Premisa falsa | partial | partial |
| Enumeración | complete ✓ | technical_error |
| Dos documentos | complete ✓ | complete ✓ |
| Respuesta parcial | partial | partial ✓ |
| Mínimo y máximo | complete ✓ | partial |
| Enumeración larga | complete ✓ | technical_error |
| Evidencia insuficiente | technical_error | partial |
| Literal dependiente | complete ✓ | complete ✓ |
| Actividad homónima | complete ✓ | complete ✓ |
| Formato repetitivo | complete ✓ | complete ✓ |
| Versión inactiva | complete ✓ | complete ✓ |
| Fuera de alcance | technical_error | technical_error |

✓ indica aprobación según la rúbrica original. G1 obtuvo **8/13**, 11 salidas válidas, 9 citas exactas en los casos con evidencia esperada y dos rechazos por incoherencia. G3 obtuvo **7/13**, 10 salidas válidas, 8 citas exactas con evidencia esperada y tres rechazos por incoherencia. Ambos tuvieron **0/2 abstenciones correctas**. Todas las llamadas terminaron con `stop`. Las referencias publicadas se resolvieron dentro del snapshot autorizado y del contexto enviado. La suficiencia semántica de esas referencias se revisó aparte.

Se comprobó la igualdad de los 13 mensajes de usuario enviados a G1 y G3, con la misma evidencia y los mismos alias. Los once casos con evidencia esperada tuvieron cobertura completa al llegar al modelo. Así, en este banco no se atribuyeron fallos a la falta de recuperación, omisión de evidencia seleccionable o exclusión por presupuesto. La dificultad en los casos sin evidencia es reconocer su ausencia o falta de pertinencia. Se mantienen como causas diferenciadas la interpretación, el respaldo de la respuesta, la citación y la coherencia del contrato. Con otros documentos esta cobertura no está garantizada.

De las ocho preguntas compartidas con el modo manual, ambos perfiles aprobaron tres en RAG. G1 ganó el caso de límites y perdió condiciones y parcial. G3 ganó parcial y perdió enumeración. Los contextos automáticos son mayores y pueden tener un orden distinto al de la selección manual. El diseño no separa el efecto de los fragmentos añadidos del efecto de su orden. En enumeración larga, G3 produjo los trece elementos y las referencias correspondientes, pero declaró «parcial» con pendientes vacíos. En límites ofreció valores sin anclar los plazos a la visita y marcó como pendiente un máximo que acababa de mencionar. En premisa falsa ambos perfiles repitieron puntos ya resueltos. Los motivos exactos y la revisión del contenido rechazado aparecen en `matriz_resultados.csv`, `revision_de_contenido.json` y las respuestas originales de cada serie.

### Rendimiento RAG

| Medición | G1 | G3 |
| --- | ---: | ---: |
| Tiempo total mediano [mínimo–máximo] | 10,21 s [8,35–18,53] | 29,18 s [19,42–63,56] |
| Recuperación mediana | 2,39 s | 2,28 s |
| Generación medida por aplicación, mediana | 8,34 s | 26,95 s |
| Carga del modelo informada por Ollama, mediana | 2,21 s | 5,36 s |
| Evaluación de entrada informada, mediana | 0,50 s | 0,31 s |
| Evaluación de salida informada, mediana | 3,61 s | 5,33 s |
| Validación por aplicación, mediana | 0,116 ms | 0,107 ms |
| Tokens de entrada informados, mediana | 1002 | 1285 |
| Tokens de salida informados, mediana | 106 | 102 |
| Tokens/s derivados de métricas Ollama, mediana | 29,47 | 19,00 |
| Consultas < 15 s / ≤ 30 s | 11/13 y 13/13 | 0/13 y 8/13 |

La primera consulta encontró su modelo al margen de la lista de residentes antes de recuperar y tardó 10,02 s en G1 y 26,92 s en G3. Las consultas siguientes encontraron el generador residente antes de recuperar. BGE-M3 se llama después de esa muestra y las duraciones de carga de Ollama evidencian recarga durante la consulta. El tramo manual sin BGE-M3 ofrece el contraste de residencias más limpio. Los rangos de la tabla incluyen errores. Ninguna consulta de la matriz estructurada manual o RAG ni la comparación natural agotó los 1400 tokens con terminación `length`. La ampliación de presupuesto quedaba condicionada a observar ese motivo.

## Estabilidad y decisión

Se repitieron premisa falsa, límites e insuficiencia para G1 y G3 con RAG. En las seis repeticiones coincidieron evidencia y alias, contenido final crudo, estado y resultado de rúbrica. G1 reprodujo su acierto en límites y falló premisa e insuficiencia. G3 reprodujo sus tres fallos. Esto documenta estabilidad en los casos y condiciones repetidos. La muestra no acredita estabilidad general.

| Perfil | Premisa | Límites | Insuficiencia |
| --- | --- | --- | --- |
| G1 | partial, 10,64 s | complete ✓, 11,10 s | technical_error, 9,22 s |
| G3 | partial, 33,53 s | partial, 47,79 s | partial, 27,63 s |

**Se conserva A como predeterminada.** G1 no alcanzó 11/13 ni diferenció las dos abstenciones. G3 obtuvo una aprobación menos, tampoco resolvió las abstenciones y registró cinco consultas por encima de 30 s. G2 mostró mejor desempeño natural que estructurado, sin evidencia suficiente para proponerlo bajo el contrato vigente. El ensayo confirma que la estructura explica algunos rechazos y que también hay errores de interpretación y citación con evidencia completa. La puerta de decisión queda sin candidato local aprobado.

Para la siguiente intervención se recomienda evaluar un proveedor generativo de mayor capacidad con el mismo banco y las mismas pruebas diagnósticas, antes de modificar arquitectura o contrato. Los resultados sobre fuentes ficticias conservan pendientes la evaluación institucional, la revisión humana de los 74 artículos, la vigencia documental, las diez consultas de la directora, la matriz de objetivos y evidencias, las treinta consultas y la validación de usabilidad. La observación 3 sigue abierta. Los tiempos medidos aportan evidencia para la observación 5 y el registro de casos y fallos para las observaciones 6 y 7.

## Reproducción y evaluación independiente

Desde la raíz del proyecto, con Ollama y Qdrant locales y la instalación de uv existente:

```bash
export UV_CACHE_DIR=/tmp/normativa-uv
mkdir -p data/diagnosticos/capacidad_generativa

uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "Consulta de prueba" --modelo qwen2.5:7b --thinking default --matriz A
uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "Consulta de prueba" --modelo qwen3:8b --thinking off --matriz A
uv run --offline --no-sync python scripts/diagnosticar_rag.py rag "Consulta de prueba" --modelo qwen3:8b --thinking on --matriz A

uv run --offline --no-sync python scripts/diagnosticar_rag.py listar --documento reglamento
uv run --offline --no-sync python scripts/diagnosticar_rag.py manual "Consulta de prueba" --chunk ID_AUTORIZADO --modelo qwen3:8b --thinking default --matriz A
uv run --offline --no-sync python scripts/diagnosticar_rag.py manual "Consulta de prueba" --chunk ID_AUTORIZADO --modelo qwen3:8b --thinking off --matriz A --formato natural

uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida /tmp/normativa-banco-resultados.json lote banco_local.json --modelo qwen3:8b --thinking off --matriz A
uv run --offline --no-sync python scripts/diagnosticar_rag.py --salida /tmp/normativa-natural-resultados.json lote banco_local.json --modelo qwen3:8b --thinking off --matriz A --formato natural

PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_capacidad.py --fase manual --salida /tmp/normativa-cap-manual.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_capacidad.py --fase natural --perfil G1 --perfil G2 --perfil G3 --salida /tmp/normativa-cap-natural.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_capacidad.py --fase rag --perfil G1 --perfil G3 --salida /tmp/normativa-cap-rag.json
PYTHONPATH=. uv run --offline --no-sync python tests/run_etapa3_capacidad.py --fase rag --perfil G1 --perfil G3 \
  --caso premisa --caso limites --caso abstencion --salida /tmp/normativa-cap-repeticion.json

uv run --offline --no-sync python scripts/validate_qdrant_chunks.py
uv run --offline --no-sync python scripts/validate_qdrant_chunks.py --collection normativa_exp_contextual
```

El formato de un banco local es una lista JSON. Los IDs se obtienen con `listar`. Omitir `fragmentos` activa el diagnóstico RAG estructurado en ese caso. El modo natural requiere fragmentos manuales en todas las filas y devuelve texto de diagnóstico. Los comandos leen el SQLite configurado y capturan en memoria las trazas del diagnóstico estructurado. Se puede seleccionar una copia con la opción global `--db`. Los bancos se procesan por orden, el resultado se guarda por caso si se indicó `--salida` y se informa un código de error al terminar si hubo fallos.

```json
[
  {"id": "manual-01", "pregunta": "Pregunta de revisión", "fragmentos": ["ID_AUTORIZADO"]},
  {"id": "rag-02", "pregunta": "Otra pregunta de revisión"}
]
```

## Archivos de la intervención

Se modificaron `src/normativa/config.py`, `src/normativa/generation/providers.py` y `scripts/diagnosticar_rag.py`. Se incorporaron `tests/run_etapa3_capacidad.py`, `tests/test_etapa3_capacidad.py` y este informe. La carpeta de evidencias contiene resultados, rúbrica y lectura de contenido, matriz CSV, solicitudes con sus prompts y esquemas, configuraciones, logs de verificación, huellas de integridad y diff revisable. Las interacciones institucionales y los experimentos de las intervenciones anteriores quedaron fuera del paquete.

## Pruebas e integridad final

| Comprobación ejecutada | Resultado |
| --- | --- |
| `uv run --offline --no-sync python -m pytest -q` con copia aislada y poblada de SQLite | 214 aprobadas, 7 omitidas por flag, código 0. 46,58 s. |
| `RUN_OLLAMA_INTEGRATION=1 uv run --offline --no-sync python -m pytest -q tests/test_etapa3_rag.py tests/test_etapa3_calidad.py -k real_ollama` con SQLite temporal | 6 aprobadas, 1 fallida y 20 fuera de la selección, código 1. 83,85 s. |
| `npm test` en frontend | 25 aprobadas, código 0. |
| `npm run build` en frontend | TypeScript y Vite completados, código 0. |
| Validador SQLite–Qdrant para `normativa` y `normativa_exp_contextual` | 565 puntos y cero discrepancias en ambas, códigos 0/0. |
| Comparación de huellas inicial y final | Código 0. SHA-256 de SQLite, vectores y payloads idénticos. |
| Compilación Python y `git diff --check` | Códigos 0. |

La integración histórica falló en `test_calidad_generativa_real_ollama[premisa]`. La respuesta corrigió la premisa y mantuvo un pendiente indebido, por lo que declaró `partial` donde se esperaba `complete`. El criterio y la falla se conservan.

SQLite conservó 565 chunks, 384 activos, 13 versiones, 12 activas y 259 trazas. Integridad SQLite `ok` y claves foráneas coherentes. El SHA-256 del archivo fue `5b6743328656f1e8f7a005194f4f434dc1a4f6effae48c2057ad7322e023da66`. La versión 2021 activa conserva 74 artículos, su PDF coincide con el hash registrado, y el control identifica una sola entrada para ese hash. La versión 2019 continúa histórica. Los procedimientos, formatos, pruebas de duplicados, controles de calidad y filtros de versión se verificaron con el corpus intacto y la suite.

El paquete de revisión contiene 70 ejecuciones identificadas por serie, perfil y caso, con 26 manuales estructuradas, 12 naturales, 26 RAG y 6 repeticiones. La revisión de solicitudes verificó la ventana y salida comunes, la ausencia de esquema en natural, los parámetros Thinking por perfil, el contrato legacy intacto y la ausencia de razonamiento interno en las exportaciones. El manifiesto permite comprobar los archivos del ZIP.
