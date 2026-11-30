# Ejecutor de bancos independientes

El ejecutor conserva el orden e ID de los casos. Acepta el perfil estable de Ollama con Qwen2.5:7b o Gemini con Gemini 3.1 Flash-Lite. Ambos usan BGE-M3, recuperación original, expansión S1 y el contrato legacy. Ollama para embeddings y Qdrant requieren endpoints locales. Los parámetros estables de recuperación y presupuesto se comprueban al iniciar.

El banco admite CSV o JSON con solo `id` y `pregunta`. El modo `directora` conserva la entrada de diez consultas y admite una rúbrica JSON opcional. El modo `definitiva` requiere 30 consultas y una rúbrica JSON separada que cubra todos los IDs. El ejecutor comprueba las referencias contra una copia temporal de SQLite y une la rúbrica a los resultados después de ejecutar las consultas. La API generativa recibe únicamente la pregunta y la evidencia seleccionada por el RAG.

Usar un directorio nuevo por ejecución. El archivo original de SQLite se abre en solo lectura y la colección Qdrant se consulta mediante el diagnóstico normal. Los resultados privados en CSV y JSON incluyen respuesta esperada y obtenida, recursos recuperados y entregados, confirmación de entrega, citas, estado, tiempos, errores y proveedor y modelo. Las huellas canónicas de los insumos se conservan en JSON. La aceptación por contrato y el dictamen humano se registran en campos separados.

Usar `--registro-intentos` con un archivo nuevo para guardar el primer resultado de cada caso durante la ejecución. `--pausa-segundos` fija el intervalo mínimo entre inicios de consulta. El intervalo queda fuera de la latencia por caso.

Los códigos de salida son 0 cuando finalizan los intentos sin error técnico, 1 si falló técnicamente algún caso y 2 si la preparación o la exportación falló. Un caso con error técnico permanece en la exportación.

[Instrumento definitivo, criterios y comandos para Ollama y Gemini](banco_definitivo/README.md)
