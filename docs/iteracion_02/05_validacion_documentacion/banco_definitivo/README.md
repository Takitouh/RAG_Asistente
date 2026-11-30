# Banco técnico definitivo de 30 preguntas

Instrumento aprobado para la validación técnica del candidato `main@f6b48e2`. El banco y la rúbrica se prepararon antes de cualquier inferencia de esta validación.

| Archivo | Uso |
|---|---|
| [30_preguntas.json](30_preguntas.json) | Preguntas en orden original, con ID y texto. Es el único contenido del instrumento que entra en el flujo RAG. |
| [rubrica_30_preguntas.json](rubrica_30_preguntas.json) | Respuesta esperada, estados admisibles, referencias, criterios y justificación por caso. Las referencias usan versión, ID de fragmento y ubicación física tal como constan en el corpus. |
| [SHA256SUMS](SHA256SUMS) | Huellas de ambos archivos para identificar la edición congelada antes de la ejecución. |

## Cotejo y cambios

La fuente de las preguntas es el banco del [ejecutor histórico](../../../../scripts/ejecutar_30_preguntas.py). Se mantuvieron en orden los 30 IDs y el texto exacto de 28 preguntas. La rúbrica se rehízo contra el Acuerdo 01-026 de 2021 y los complementos autorizados P-DC-29 v3 y F-DC-125 v2. Se cotejaron las disposiciones y sus páginas físicas en los PDF locales y se resolvieron las referencias en SQLite. La rúbrica detalla la justificación por ID.

- **D02** incorpora la posibilidad condicionada de dos periodos académicos consecutivos del parágrafo del art. 33. **D02, D03, R10 y A19** distinguen los planes aprobados por el MEN antes y después de la aplicación del Decreto 1330 de 2019, el plazo de culminación y la oportunidad de entrega del informe.
- **D05, R12 y R13** actualizan los conceptos de evaluación, el régimen cualitativo o cuantitativo y el flujo de entrega y correcciones. Los ocho días de ajustes en el flujo correspondiente de P-DC-29 se califican como recomendación.
- **D08** conserva la formulación de «mínimo» para comprobar que se corrija la premisa. El art. 46 fija 160 horas de intensidad para planes anteriores y ambos parágrafos mencionan un mínimo de 25 estudiantes. Ese dato es opcional en D08.
- **R11, E15, E16 y A21** remiten al art. 16, con exclusión del régimen posterior al Decreto 1330. La condición empresarial de Práctica se refiere a motivos ajenos al desarrollo de su actividad económica. R11 incorpora la rematrícula con el pago correspondiente y la ausencia de nota del art. 33 para planes posteriores.
- **E18** distingue el límite permitido de tres de la aceptación sujeta a criterios.
- **A22** distingue la nueva propuesta sobre otra temática del art. 34 de la retoma del espacio acreditable en los supuestos del art. 33.
- **S23–S25** comprueban límites distintos. El corpus contiene reglas de pago, menciones al correo del programa y un procedimiento de notificación. Las preguntas piden una tarifa, una dirección concreta o una cita personal que esos pasajes no proporcionan.
- **V29–V30** sustituyen instrucciones de administración por preguntas. V29 solicita evidencia exclusivamente de 2019, que permanece inactivo. V30 consulta directamente la lista de 2021. Ambas se evalúan en el mismo snapshot autorizado.

La activación de un documento en el corpus identifica el alcance del ensayo. La confirmación institucional de vigencia sigue el proceso documentado para el proyecto. [Confirmaciones pendientes](../04_confirmaciones_vigencia.md)

## Calificación humana

Por caso, usar `cumple`, `parcial`, `no_cumple` o `no_aplica` en las dimensiones pertinentes y justificar el dictamen en las observaciones. Cotejar cada afirmación con sus citas. Se admiten paráfrasis y evidencia equivalente de la misma versión autorizada si conservan condiciones, actores, cantidades, unidades y plazos. La lista de referencias señala los pasajes de control y, en los casos de falta de dato, las referencias para una orientación opcional. Una abstención pura carece de citas. Una respuesta parcial debe citar la orientación sustantiva que efectivamente ofrece.

Registrar pertinencia de la recuperación, fidelidad normativa, cobertura, exactitud de las citas, separación de versiones, manejo de la premisa, abstención, error técnico y latencia. Usar `dictamen_humano` para la valoración global. La aceptación por contrato es un dato técnico. Las llamadas fallidas se conservan en el denominador y se anotan con la causa técnica disponible. El banco carece de un umbral nuevo agregado. La revisión de resultados debe mostrar las métricas por proveedor y el número de errores, abstenciones y respuestas limitadas.

## Ejecución tras la aprobación

Desde la raíz, con el mismo corpus autorizado y ambos servicios de recuperación disponibles. Los comandos requieren directorios de salida nuevos. La rúbrica solo se une al resultado después de completar los intentos.

```sh
banco=docs/iteracion_02/05_validacion_documentacion/banco_definitivo
(cd "$banco" && sha256sum -c SHA256SUMS)

LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b QDRANT_COLLECTION=normativa \
  uv run --offline --no-sync python -m scripts.evaluar_banco definitiva "$banco/30_preguntas.json" \
  --rubrica "$banco/rubrica_30_preguntas.json" --salida data/validacion_definitiva/ollama \
  --registro-intentos data/validacion_definitiva/ollama_intentos.json

LLM_PROVIDER=gemini LLM_MODEL=gemini-3.1-flash-lite QDRANT_COLLECTION=normativa \
  uv run --offline --no-sync python -m scripts.evaluar_banco definitiva "$banco/30_preguntas.json" \
  --rubrica "$banco/rubrica_30_preguntas.json" --salida data/validacion_definitiva/gemini --autorizar-gemini \
  --pausa-segundos 15 --registro-intentos data/validacion_definitiva/gemini_intentos.json
```

Configurar `GOOGLE_API_KEY` solo en el entorno privado del backend. La bandera `--autorizar-gemini` se usa tras obtener la autorización de envío. Gemini recibe la pregunta y los pasajes seleccionados. El ejecutor guarda los resultados en JSON y CSV privados, con huellas canónicas de los dos insumos. Los dos proveedores conservan su estimador de contexto original. Una diferencia en la cantidad de fragmentos entregados forma parte de la configuración evaluada.

## Verificación previa a inferencia

El cotejo verificó 30 IDs y 97 referencias en el snapshot autorizado. Las huellas de los PDF de 2021, P-DC-29 y F-DC-125 coincidieron con SQLite. También se confirmó que 2019 está inactivo. La huella de SQLite operativo coincidió antes y después del cotejo. Las pruebas dirigidas del ejecutor, diagnóstico y proveedores registraron 36 aprobadas. Los transportes generativos se simularon durante estas pruebas.
