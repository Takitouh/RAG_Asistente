# Prueba funcional local con Ollama

**Resultado: aprobada para el caso acotado.** Ejecución del 9 de diciembre de 2026 sobre el código exportado de `a13b6dbea683fb08ef8cbb642dffb7f42b59a916`, candidato del banco formal. `fa3d073` incorpora cambios de identidad y presentación posteriores al candidato. Esta ejecución acredita el SHA ensayado.

| Control | Resultado |
| --- | --- |
| Proveedor | Ollama 0.24.0 en loopback. Qwen2.5:7b con digest `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`. |
| Embeddings | BGE-M3 con digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`. 1.024 dimensiones. |
| Corpus de ensayo | Cuatro fragmentos de los arts. 1 y 2 de 2021 y dos fragmentos homólogos de 2019. Solo 2021 quedó activo en la copia de ensayo. |
| Consulta única | «En el artículo 2 del Reglamento de Trabajo de Grado, ¿qué término se usa en modalidad virtual en lugar de “curso”?». |
| Respuesta y cita | `complete`. El asistente respondió «módulo». Citó el art. 2, parágrafo 2, página física 3 del Acuerdo 01-026 de 2021, fragmento `uts_tg_2021_art_2_par_2`. |
| Tiempo observado | 12.760,4 ms totales, 157,6 ms de recuperación y 12.146,3 ms de generación. Una observación, con límite externo de 180 s. |
| Integridad | Una traza en la copia SQLite, `PRAGMA quick_check` devolvió `ok`. La huella de SQLite operativa coincidió antes y después. |

El ensayo se ejecutó con el perfil `legacy`, verificador e historial externo deshabilitados y un intento generativo. Se usó `scripts.validation_corpus.validation_corpus` para aislar el corpus sin trazas históricas. Qdrant local en memoria recibió seis vectores nuevos de la muestra. Se invocó `RAGService.query` desde el checkout aislado. Las llamadas de embeddings y generación a Ollama fueron reales. El banco de 30 preguntas conserva su ejecución original.

La prueba cubre una consulta normativa, el encadenamiento de recuperación y generación y la versión de la cita. El cliente Qdrant en memoria avisó que sus índices de payload no tienen efecto en ese modo. Esta ejecución deja fuera el servidor Qdrant, la ruta web, el corpus completo, la carga concurrente y la extrapolación de tiempos. Las conclusiones del banco formal de Gemini permanecen asociadas a esa campaña.
