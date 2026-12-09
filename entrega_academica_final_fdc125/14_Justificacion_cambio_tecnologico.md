# Cambio tecnológico y presupuesto

La propuesta contempló la ejecución local de Ollama con Qwen2.5:7b y BGE-M3. El despliegue demostrativo remoto permitió acceder por HTTPS desde otros equipos y gestionar una instalación común. La incorporación de Gemini desacopló la inferencia generativa de los recursos del servidor y conservó la ejecución local como alternativa. SQLite, el índice Qdrant, BGE-M3, la gestión de versiones y la composición de citas permanecen bajo el control de la aplicación.

| Evaluación técnica | Modelo y referencia | Resultado y límite |
| --- | --- | --- |
| Primera iteración, 24 de noviembre | Ollama Qwen2.5:7b, evidencia Git `dd6991b`, corpus de 2019 | 24 correctas, 6 parciales en la calificación histórica. Se identificó después al menos una abstención incorrecta. Mediana 39,20 s. Antecedente con distinta normativa y rúbrica. |
| Comparación del 29 de noviembre | `f6b48e2`, Qwen2.5:7b y Gemini 3.1 Flash-Lite, 30 preguntas por proveedor | Qwen obtuvo 7 correctas, 15 parciales, 4 incorrectas y 4 errores técnicos, mediana 18,97 s. Gemini obtuvo 15 correctas, 14 parciales, 0 incorrectas y 1 error técnico, mediana 14,47 s. Los candidatos coincidieron en 30/30 pares. El contexto enviado coincidió en 10/30; el conteo de presupuesto del proveedor afectó parte de la comparación. |
| Candidato formal del 4 de diciembre | `a13b6db`, Gemini 3.1 Flash-Lite, BGE-M3 y corpus ampliado | 14 cumple, 10 parcial y 6 no cumple. Mediana 2,70 s, rango 1,62–18,71 s. A19 y R11 bloquean la publicación. Los resultados pertenecen a una configuración posterior y a un dictamen preliminar. |

La comparación del 29 de noviembre sustenta el uso de Gemini en ese entorno por menor mediana y mayor número de respuestas correctas según la rúbrica. Las diferencias de contexto y configuración limitan la atribución causal al modelo. El proveedor externo introduce dependencia de red, cuotas, disponibilidad y tratamiento de información. Se observaron indisponibilidad y errores técnicos en rondas históricas. La política de historial externo está deshabilitada por defecto. [Resultados y configuración local](Evidencia_ejecucion_local.md).

El autor informa que empleó la modalidad gratuita de la API de Gemini. La documentación de Google describe un nivel gratuito sujeto a elegibilidad, cuotas y modelo. Esta evidencia acredita la modalidad informada para la generación, sin un valor contable total de infraestructura. OpenRouter se incluyó como adaptador y se verificó por simulación. [Precios de la API de Gemini](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite).

| Rubro | Evidencia disponible | Importe |
| --- | --- | --- |
| API Gemini | Modalidad gratuita informada por el autor y nivel gratuito documentado por el proveedor | PENDIENTE: Soporte de facturación del proyecto si se requiere respaldo contable. |
| AWS EC2, almacenamiento y red | Instancia demostrativa citada en el F-DC-125 | PENDIENTE: Facturas o créditos, región, periodo, configuración y costos efectivos. |
| Dominio y Cloudflare | Dominio y HTTPS consignados en el F-DC-125 | PENDIENTE: Soportes de registro, renovación, servicio y plan efectivo. |
| Operación local y trabajo | Entorno de desarrollo y dedicación previstos en el expediente | PENDIENTE: Cotejar presupuesto aprobado, ejecución efectiva y soportes con el autor. |
