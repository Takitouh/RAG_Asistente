# Matriz de trazabilidad F-DC-124

Concepto aprobado mediante **Acta 20** y coincidencia literal entre los objetivos del F-DC-124 aprobado y el F-DC-125, según la confirmación del autor. La transcripción de objetivos usa la sección 1.3 del F-DC-125 de diciembre. El plan y los productos se contrastaron con las tablas 1 y 2 de la propuesta diligenciada disponible. Esa copia histórica conserva redacción anterior de los objetivos y el campo de concepto en blanco. El sustento institucional de la aprobación corresponde al Acta 20.

## Objetivos del expediente aprobado

**General**. Desarrollar un prototipo web basado en generación aumentada por recuperación (RAG) que permita consultar, mediante lenguaje natural, el Reglamento de Trabajo de Grado de la Universitaria Tecnológica de Santander a partir de un corpus oficial y versionado, generando respuestas sustentadas en evidencia normativa verificable, con identificación de la versión consultada, abstención ante evidencia insuficiente y actualización controlada del corpus frente a eventuales cambios normativos.

**OE1**. Analizar el Reglamento de Trabajo de Grado, su estructura, vigencia y versiones, junto con las necesidades de consulta de los usuarios, para definir los requerimientos funcionales y no funcionales del prototipo y los criterios de organización, trazabilidad, versionado y actualización del corpus documental.

**OE2**. Diseñar la arquitectura y el flujo RAG del prototipo, incluyendo los componentes de ingesta y procesamiento documental, recuperación de información, gestión de versiones, construcción de citas verificables y abstención ante evidencia insuficiente.

**OE3**. Implementar un prototipo web funcional que gestione el corpus documental versionado, recupere información normativa y genere respuestas sustentadas con identificación de la fuente y la versión consultada, citas verificables y mecanismos de abstención.

**OE4**. Validar el funcionamiento técnico y la usabilidad del prototipo mediante un banco trazable de preguntas y pruebas controladas con una muestra previamente definida de estudiantes y docentes, evaluando la pertinencia de la recuperación, la fidelidad de las respuestas, la exactitud de las citas, la separación entre versiones documentales, la capacidad de abstención y el tiempo de respuesta.

## Plan de actividades y resultados

Las semanas corresponden a la programación del F-DC-124. Las evidencias y estados corresponden al expediente ejecutado.

| Código | Actividad | Semanas | Evidencia | Estado |
| --- | --- | --- | --- | --- |
| 1.1 | Revisión de antecedentes y fundamentos relacionados con RAG, consulta documental y sistemas normativos. | 1-2 | F-DC-125, marco referencial, y apartado 1 de análisis | Documentado |
| 1.2 | Identificación, recopilación y verificación de vigencia de los documentos oficiales que conformarán el corpus. | 1-3 | Inventario de 13 versiones y huellas. Confirmaciones de vigencia de Etapa 5 | Identidad acreditada. Conserva confirmaciones de vigencia según fuente |
| 1.3 | Caracterización del Reglamento de Trabajo de Grado, su estructura, versiones, documentos complementarios y tipos de consulta esperados. | 2-4 | Análisis, §§2–3 y 7. Inventario y matriz de 74 artículos | Documentado |
| 1.4 | Levantamiento y especificación de requerimientos funcionales, no funcionales y de seguridad. | 3-5 | Análisis, §5, requisitos RF, RNF y RS | Documentado |
| 1.5 | Elaboración de historias de usuario, criterios de aceptación y banco preliminar de preguntas de validación | 4-5 | Análisis, §6, HU-01 a HU-04 con BDD. Banco inicial archivado | Documentado |
| 2.1 | Diseño de la arquitectura general y definición de los componentes del prototipo. | 4-6 | Diseño, §§1–2. Diagramas del Anexo C | Documentado |
| 2.2 | Diseño del modelo de datos y de la gestión de documentos, metadatos y versiones. | 5-6 | Diseño, §§3–4, y modelo SQLite actualizado del Anexo C | Documentado |
| 2.3 | Diseño del flujo de interacción y de la interfaz web de consulta. | 5-7 | Diseño, §5.3. Capturas locales archivadas en el Anexo D | Documentado |
| 2.4 | Diseño del flujo RAG, incluyendo preparación documental, segmentación, recuperación, generación, citación y abstención. | 6-8 | Diseño, §5, y diagramas C05–C09 del expediente | Documentado |
| 2.5 | Definición de consideraciones de seguridad, permisos de acceso y estrategia general de pruebas. | 7-8 | Diseño, §6. Manual técnico y plan de evaluación de Etapa 5 | Documentado |
| 2.6 | Revisión y ajuste del banco de preguntas, respuestas esperadas y fuentes normativas de referencia. | 7-9 | Banco y rúbrica congelados, Etapa 5. Cotejo de 97 referencias de control para la comparación | Documentado |
| 3.1 | Preparación e ingesta del corpus documental, registro de metadatos y gestión inicial de versiones. | 6-9 | Inventario y procesamiento documental del Anexo E | Implementado |
| 3.2 | Implementación y pruebas de la estrategia de segmentación e indexación del corpus. | 8-10 | Cotejo automatizado Poppler, matriz de 74 artículos e integridad de 565 puntos | Implementado. Cotejo humano individual abierto |
| 3.3 | Implementación y pruebas del mecanismo de recuperación de información. | 9-11 | Recuperación híbrida y selección de evidencia en el candidato. Evidencia de enumeraciones | Implementado. Cobertura variable |
| 3.4 | Integración y pruebas del modelo generativo con el contexto recuperado. | 10-12 | Comparación `f6b48e2`, banco en `a13b6db` y comprobación local con Ollama | Implementado. Alcance local acotado |
| 3.5 | Implementación y pruebas de la presentación de citas, fuentes, versiones y mecanismo de abstención. | 11-13 | Citas de SQLite y pruebas de abstención y versión. Cita del artículo 2 en la prueba local | Implementado. Persisten errores normativos del banco |
| 3.6 | Desarrollo e integración de la interfaz web con los servicios del sistema. | 9-14 | Frontend integrado, 52 Vitest archivadas y capturas locales | Implementado |
| 3.7 | Integración de gestión documental, permisos, trazabilidad de consultas, manejo de errores y medidas básicas de seguridad. | 12-15 | Pruebas de sesión, aislamiento de trazas y manejo de errores | Implementado |
| 3.8 | Ejecución de pruebas técnicas y de integración, corrección de errores y ajustes del prototipo. | 13-16 | Anexo F. 498 Pytest y 52 Vitest aprobadas en el candidato, con omisiones y xfail registrados | Ejecutado |
| 3.9 | Configuración del despliegue y preparación de una versión funcional para la validación integral. | 15-17 | Dockerfile, Compose y procedimientos de despliegue. Registro de demostración en el F-DC-125 | Preparado. Conciliación del VPS abierta |
| 4.1 | Consolidación del banco de 30 preguntas, definición de las respuestas esperadas, fuentes normativas y criterios de evaluación técnica. | 12-16 | Banco definitivo, rúbrica y huellas. 30 preguntas | Completado |
| 4.2 | Ejecución de las pruebas técnicas del prototipo para evaluar recuperación, fidelidad de las respuestas, correspondencia de citas, abstención, manejo de versiones y tiempo de respuesta. | 17-19 | Banco formal: 14 cumple, 10 parcial, 6 no cumple. Mediana 2,70 s | Ejecutado. Dictamen humano pendiente |
| 4.3 | Diseño y aplicación de la validación controlada con estudiantes y docentes mediante tareas representativas de consulta, comprensión de respuestas y verificación de fuentes. | 19-20 | Consentimiento, guía y Likert de 10 afirmaciones. Distribución prevista 5 Tecnología, 5 Ingeniería y 4 docentes | Diseño acreditado. Aplicación a cargo del autor |
| 4.4 | Análisis conjunto de los resultados técnicos y de usuario, identificación de errores, dificultades de interacción y oportunidades de mejora del prototipo. | 20-21 | Análisis técnico A19, R11, D03 y R12, entre otros. Estructura de análisis de usabilidad | Análisis técnico disponible. Análisis con usuarios pendiente |
| 4.5 | Implementación de los ajustes derivados de la validación y ejecución de pruebas de comprobación sobre los componentes modificados. | 16-22 | Cierre de recomendaciones y PI05 focalizado. A19 y R11 permanecen bloqueantes | Ajustes técnicos acreditados. Efecto con usuarios pendiente |
| 4.6 | Consolidación del informe de validación, manual técnico, manual de usuario, repositorio, documentación de despliegue y preparación de la versión final para entrega. | 21-22 | Manuales, código, informe de pruebas, expediente y diagnóstico VPS | Documentación disponible. Cierre institucional y comprobación del VPS abiertos |

## Cinco productos comprometidos

| Producto de la tabla 1 | Objetivo | Entrega y límite |
| --- | --- | --- |
| 1. Documento de análisis y especificación | OE1 | Original disponible con análisis, requisitos, cuatro historias, criterios BDD, inventario y trazabilidad. La vigencia se acredita por fuente y fecha. |
| 2. Paquete de diseño del prototipo | OE2 | Original disponible con arquitectura, persistencia, flujos, interfaces y seguridad, complementado por los diagramas y el plan de evaluación. |
| 3. Prototipo web funcional del asistente RAG | OE3 | Candidato, fuentes, administración y cierre técnico disponibles. El caso local acreditó procesamiento vectorial, generación y cita. La correspondencia de la imagen del VPS sigue abierta. |
| 4. Banco de pruebas e informe de validación técnica y con usuarios | OE4 | Banco de 30, rúbrica, resultados y pruebas técnicas disponibles. Se conservan dictamen humano y aplicación con participantes como actividades pendientes. |
| 5. Repositorio y documentación del producto | Todos | Código, configuración permitida, historial local, manuales y documentación operativa disponibles. El acceso a GitHub y la entrega institucional se registran por separado. |

[Originales y rutas](04_Referencias_FDC125.md) · [Anexos y canales](06_Anexos_publicos.md) · [Prueba local](02_Prueba_funcional_Ollama.md).
