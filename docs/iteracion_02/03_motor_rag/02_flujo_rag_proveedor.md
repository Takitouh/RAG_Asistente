# Arquitectura RAG y proveedores en 1.0.0

1. FastAPI comparte la interfaz React, el API de consulta y el panel de administración. El servicio determina el conjunto de versiones activas, revisadas y procesadas.
2. BGE-M3 en Ollama genera el embedding de la pregunta. Qdrant realiza la búsqueda semántica filtrada por versiones autorizadas. SQLite aporta coincidencias léxicas y referencias explícitas.
3. La fusión estable toma cinco semillas. S1 expande hasta dos unidades estructurales y mantiene documento, versión y límites de página.
4. SQLite verifica la identidad y el texto de la evidencia. El selector respeta el presupuesto y entrega hasta catorce fragmentos. La ventana configurada es de 10.240 unidades, con reserva de 1.400 para salida y 256 para plantilla.
5. El backend envía el prompt y el esquema `legacy` al `LLMProvider` configurado. Ollama es el valor predeterminado. Gemini y OpenRouter se seleccionan mediante variables del backend. Las credenciales quedan en ese entorno.
6. El backend valida la estructura, la coherencia y los alias devueltos. Las citas se construyen con identificadores y metadatos autorizados. La API distingue respuestas, abstenciones y errores técnicos.
7. SQLite conserva las trazas de consulta. La captura privada de diagnóstico utiliza una proyección saneada de la estructura de la respuesta original.

La modalidad externa transmite la pregunta y los pasajes seleccionados a la API generativa. La recuperación, los embeddings y el almacenamiento siguen en la instalación operada por el proyecto. La cota conservadora por bytes puede recortar contexto externo antes que el contador BPE de Ollama. La configuración A usa la colección `normativa` y conserva desactivada la segunda inferencia.

[Configuración de proveedores](23_proveedores_generativos.md) · [Consolidación y limitaciones](24_consolidacion_1_0.md) · [Registro de la corrección arquitectónica](07_correccion_arquitectonica.md)
