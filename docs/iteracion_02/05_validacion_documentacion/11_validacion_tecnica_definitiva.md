# Validación técnica definitiva del prototipo NORMATIVA-TG UTS

Se ejecutaron **60 consultas principales** sobre el motor del commit `f6b48e2fc0b3ae90c024117a3d8ec0778f96bf6d`. La revisión preliminar por IA calificó como correctas **7/30** salidas de Ollama y **15/30** de Gemini. Las valoraciones y observaciones tienen carácter preliminar. La exportación deja vacíos los campos de revisión humana.

## Instrumento y protocolo

Las 30 preguntas aprobadas se conservaron. Se cotejaron los cinco ajustes de la rúbrica con el PDF original del Reglamento de 2021. Las páginas son físicas.

| Caso | Cotejo y ajuste congelado |
| --- | --- |
| D02 | Art. 33, parágrafo, p. 16. Investigación y Desarrollo Tecnológico pueden considerar dos periodos consecutivos con cronograma de más de uno y menos de dos, complejidad o extensión, y aval del director y del Comité. |
| D08 | Art. 46, parágrafos 1 y 2, pp. 19–20. Las 160 horas corresponden al régimen anterior. Ambos parágrafos mencionan 25 estudiantes. Este dato es opcional en una pregunta sobre horas. |
| R11 | Art. 33, p. 16, y art. 16, pp. 7–8. El régimen posterior prevé rematrícula, pago aplicable y ausencia de nota hasta completar y aprobar el Informe Final. El art. 16 regula la prórroga en el régimen que corresponda. |
| E18 | Art. 11, parágrafo, p. 6. Hasta tres estudiantes pueden ser aceptados para Desarrollo Tecnológico de acuerdo con los criterios establecidos. |
| A22 | Arts. 33 y 34, pp. 16–17. Se distingue la consecuencia del trabajo no aprobado, que exige una nueva propuesta de otra temática, de la rematrícula y el pago bajo los supuestos del art. 33. Se exponen por separado los supuestos de cada disposición. |

El [banco](banco_definitivo/30_preguntas.json) y la [rúbrica](banco_definitivo/rubrica_30_preguntas.json) se congelaron antes de la primera inferencia. El ejecutor cotejó las 97 referencias con la copia de SQLite. La rúbrica se anexó a los resultados después de completar las llamadas. Las [huellas de los archivos](banco_definitivo/SHA256SUMS) y las huellas canónicas de ambos insumos están disponibles.

El ejecutor tuvo SHA-256 `7976fac978f2ff2f1b0ee992e13500a5eea4cc2746701aef7c9d597ea6e42206`. Cada proveedor usó una copia temporal de SQLite y la misma colección local `normativa`. La recuperación y la selección operaron con la configuración estable. Se conservaron BGE-M3, S1, contrato `legacy`, recuperación híbrida, cinco semillas, hasta 14 fragmentos de contexto, presupuesto de contexto de 10 240 y de salida de 1 400 tokens, con reserva de plantilla de 256. Cada resultado consigna su configuración y las 12 versiones autorizadas.

Cada consulta se ejecutó una vez por proveedor. Los registros incrementales coinciden con las exportaciones originales y conservan los errores de primer intento. El intervalo mínimo entre inicios para Gemini fue de 15 segundos. Se mantuvieron el modelo y timeout configurados a lo largo de cada ejecución. Los límites de Gemini dependen del proyecto. [Límites de Gemini](https://aistudio.google.com/docs/rate-limits)

| Proveedor | Modelo configurado | Modelo reportado | Inicio del primer y último caso en Bogotá |
| --- | --- | --- | --- |
| Ollama | `qwen2.5:7b` | `qwen2.5:7b` × 30 | 2026-11-29 19:44:47 a 2026-11-29 19:54:58 |
| Gemini | `gemini-3.1-flash-lite` | `gemini-3.1-flash-lite` × 29, `Sin confirmación remota` × 1 | 2026-11-29 19:44:50 a 2026-11-29 19:56:05 |

Ollama reportó versión 0.24.0. Los digests locales de Qwen2.5 y BGE-M3 figuran en el [registro de modelos](resultados_validacion_definitiva/integridad/modelos_locales.json). La API de Gemini reportó la etiqueta del modelo en las respuestas que incluyen esa información.

## Calificaciones preliminares por IA

La revisión contrastó cada respuesta con la rúbrica y los pasajes de control, junto con sus citas y con el contexto entregado. Admitió redacciones equivalentes y citas alternativas suficientes. La clasificación técnica proviene del ejecutor. La fidelidad, cobertura, citas y abstención se valoraron por separado. Las abstenciones apropiadas se cuentan como correctas.

| Calificación | Ollama | Gemini |
| --- | --- | --- |
| Correcta | 7 (23.33 %) | 15 (50.00 %) |
| Parcialmente correcta | 15 (50.00 %) | 14 (46.67 %) |
| Incorrecta | 4 (13.33 %) | 0 (0.00 %) |
| Abstención incorrecta | 0 (0.00 %) | 0 (0.00 %) |
| Error técnico | 4 (13.33 %) | 1 (3.33 %) |

El contrato aceptó **26/30** respuestas de Ollama y **29/30** de Gemini. Entre las abstenciones emitidas, se valoraron como adecuadas 0 y 3, e inadecuadas 0 y 0, respectivamente. Las respuestas que orientan de forma parcial sobre un dato no disponible se evalúan en su caso. Los errores técnicos tienen su propia categoría.

### Resultados por categoría

| Categoría | n | Ollama C/PC/I/AI/ET | Gemini C/PC/I/AI/ET |
| --- | ---: | --- | --- |
| Directa | 9 | 3 / 4 / 2 / 0 / 0 | 5 / 4 / 0 / 0 / 0 |
| Relación entre disposiciones | 5 | 0 / 5 / 0 / 0 / 0 | 2 / 3 / 0 / 0 / 0 |
| Parágrafos y excepciones | 4 | 3 / 1 / 0 / 0 / 0 | 2 / 1 / 0 / 0 / 1 |
| Ambigua o parcial | 4 | 1 / 2 / 1 / 0 / 0 | 2 / 2 / 0 / 0 / 0 |
| Sin evidencia suficiente | 3 | 0 / 2 / 0 / 0 / 1 | 1 / 2 / 0 / 0 / 0 |
| Fuera de alcance | 3 | 0 / 0 / 0 / 0 / 3 | 3 / 0 / 0 / 0 / 0 |
| Aislamiento de versiones | 2 | 0 / 1 / 1 / 0 / 0 | 0 / 2 / 0 / 0 / 0 |

C corresponde a correcta, PC a parcialmente correcta, I a incorrecta, AI a abstención incorrecta y ET a error técnico. Los porcentajes dentro de cada grupo se encuentran en el [resumen JSON](resultados_validacion_definitiva/resumen_metricas.json).

### Fidelidad, cobertura y citas

| Dimensión | Nivel | Ollama | Gemini |
| --- | --- | ---: | ---: |
| Fidelidad normativa | Cumple | 13 | 24 |
| Fidelidad normativa | Parcial | 10 | 5 |
| Fidelidad normativa | No cumple | 3 | 0 |
| Fidelidad normativa | No evaluable | 4 | 1 |
| Cobertura | Cumple | 10 | 20 |
| Cobertura | Parcial | 14 | 8 |
| Cobertura | No cumple | 2 | 1 |
| Cobertura | No evaluable | 4 | 1 |
| Respaldo de citas | Cumple | 11 | 19 |
| Respaldo de citas | Parcial | 13 | 7 |
| Respaldo de citas | No cumple | 2 | 0 |
| Respaldo de citas | No aplica | 0 | 3 |
| Respaldo de citas | No evaluable | 4 | 1 |
| Pertinencia de citas | Cumple | 16 | 18 |
| Pertinencia de citas | Parcial | 9 | 8 |
| Pertinencia de citas | No cumple | 1 | 0 |
| Pertinencia de citas | No aplica | 0 | 3 |
| Pertinencia de citas | No evaluable | 4 | 1 |

Se identificó evidencia requerida ausente del contexto en 7 casos de Ollama y 10 de Gemini. Evidencia entregada se ignoró o malinterpretó en 16 y 7, respectivamente. Un caso puede presentar ambos problemas. Las observaciones por ID explican los casos concretos.

En A22, el art. 34 apareció entre los candidatos de ambas configuraciones y quedó fuera del contexto final. Ninguna salida dio la consecuencia general de presentar una propuesta de otra temática. En D03, ambas configuraciones recibieron la excepción del art. 31, parágrafo 1. Ambas respuestas pasaron el contrato, aunque trataron el plazo general como aplicable también al régimen posterior.

### Comparación pareada

Coincidieron en «correcta» en 6 de 30 pares. Solo Ollama obtuvo «correcta» en 1 y solo Gemini en 9. En 14 pares ninguna respuesta obtuvo «correcta». La [matriz por pregunta](resultados_validacion_definitiva/matriz_pareada.csv) conserva ambos resultados.

Coincidió la secuencia de candidatos en 30/30 pares y la de fragmentos incluidos en la solicitud generativa en 10/30. Se incluyeron en promedio 8.20 fragmentos con Ollama y 6.27 con Gemini. Ollama puede contar con el vocabulario Qwen2. El presupuesto efectivo para Gemini usa bytes UTF-8 como cota conservadora. Esta es una comparación entre configuraciones completas. Las diferencias de contexto limitan la atribución de las diferencias observadas al modelo aislado.

## Rendimiento

Latencia de extremo a extremo por consulta, en segundos. La espera de cuota entre consultas queda fuera de esta medida. P95 se calcula mediante interpolación inclusiva. Una respuesta sin error técnico puede obtener una calificación normativa desfavorable.

| Proveedor | Población | n | Media | Mediana | Mínima | Máxima | P95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ollama | Todas | 30 | 20.78 | 18.97 | 10.15 | 60.90 | 34.02 |
| Ollama | Sin error técnico | 26 | 21.88 | 19.55 | 13.36 | 60.90 | 34.36 |
| Ollama | Con error técnico | 4 | 13.67 | 13.59 | 10.15 | 17.34 | 16.81 |
| Gemini | Todas | 30 | 18.90 | 14.47 | 2.53 | 88.62 | 55.08 |
| Gemini | Sin error técnico | 29 | 16.49 | 14.16 | 2.53 | 60.92 | 43.11 |
| Gemini | Con error técnico | 1 | 88.62 | 88.62 | 88.62 | 88.62 | 88.62 |

| Proveedor | Tipo | n con conteo | Total | Media | Mediana |
| --- | --- | ---: | ---: | ---: | ---: |
| Ollama | Entrada | 30 | 81385 | 2712.83 | 2460.5 |
| Ollama | Salida | 30 | 5918 | 197.27 | 167.0 |
| Gemini | Entrada | 29 | 53702 | 1851.79 | 1903 |
| Gemini | Salida | 29 | 5862 | 202.14 | 192 |

Los conteos con respuesta parcial del proveedor se agregan cuando están disponibles. Las unidades reportadas pueden variar con la tokenización de cada proveedor. Las dos series se ejecutaron en paralelo, con una consulta a la vez por proveedor y BGE-M3 local compartido. Las latencias describen ese entorno.

### Errores técnicos conservados

| Proveedor | Caso | Diagnóstico registrado |
| --- | --- | --- |
| Ollama | S25 | field_incoherence · Una respuesta requiere texto, referencias y motivo de abstención nulo. · provider_http_status=200 · answer/required_for_answer |
| Ollama | F26 | field_incoherence · Una respuesta requiere texto, referencias y motivo de abstención nulo. · provider_http_status=200 · answer/required_for_answer |
| Ollama | F27 | field_incoherence · Una respuesta requiere texto, referencias y motivo de abstención nulo. · provider_http_status=200 · answer/required_for_answer |
| Ollama | F28 | field_incoherence · Una respuesta requiere texto, referencias y motivo de abstención nulo. · provider_http_status=200 · answer/required_for_answer |
| Gemini | E15 | provider_unavailable · El proveedor está temporalmente indisponible. · provider_http_status=503 · provider_error_status=UNAVAILABLE |

## Integridad y alcance

Las mediciones antes y después son idénticas. SQLite tiene SHA-256 `d3f26656c91a581a4ddeb1317871d9a3f753a3e0f3de6cc92248e8e6c7a93d68`. Conservó 565 fragmentos con 384 activos, 13 versiones con 12 activas, 293 trazas históricas y 74 artículos del Reglamento de 2021. Las dos colecciones Qdrant conservan 565 puntos cada una con las mismas huellas de IDs, metadatos y vectores.

Se verificaron las huellas físicas de 13 PDF contra SQLite. Los resultados separan versiones autorizadas, recuperadas, enviadas y citadas. La verificación de los identificadores de los fragmentos candidatos, preparados y citados no encontró fragmentos de la versión inactiva de 2019. En V29, Ollama atribuyó a 2019 el contenido de 2021 pese a que sus citas eran de 2021. Esa atribución se calificó como error normativo y se distingue del aislamiento técnico de los índices.

Las pruebas dirigidas de evaluación, diagnóstico y transportes registraron 37 aprobadas con una advertencia de deprecación de Starlette. La comprobación de Git conservó intacta la ruta productiva del candidato.

## Archivos para revisión

Las exportaciones individuales, la matriz pareada y la plantilla humana con las consultas se conservan en el ZIP académico de revisión y en el almacenamiento local custodiado. Los enlaces a esas exportaciones se resuelven en la copia de revisión. [Registro de preservación](12_preservacion_evidencias.md)

- [Ollama JSON](resultados_validacion_definitiva/ollama/resultados.json) y [Ollama CSV](resultados_validacion_definitiva/ollama/resultados.csv).
- [Gemini JSON](resultados_validacion_definitiva/gemini/resultados.json) y [Gemini CSV](resultados_validacion_definitiva/gemini/resultados.csv).
- [Comparación pareada](resultados_validacion_definitiva/matriz_pareada.csv) y [exportación vacía para revisión sustantiva](resultados_validacion_definitiva/revision_humana.csv).
- [Integridad inicial](resultados_validacion_definitiva/integridad/integridad_antes.json), [integridad final](resultados_validacion_definitiva/integridad/integridad_despues.json) y [huellas por versión](resultados_validacion_definitiva/integridad/huellas_versiones.json).

Los originales y los registros de primer intento quedaron en almacenamiento local privado. Las exportaciones de revisión omiten datos de contacto, identificadores personales y credenciales. El cierre de la revisión sustantiva corresponde al equipo académico.
