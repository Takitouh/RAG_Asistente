# Línea base de la intervención

- Git limpio al iniciar, commit `ddc0801`. Se preservan `09_prompt_linea_base.txt` y `09_resultados_experimentos.json`, que corresponden a experimentos anteriores.
- Prompt y esquema efectivos al inicio en `10_prompt_linea_base.txt` y `10_esquema_linea_base.json`.
- Configuración efectiva sin .env ni variables RAG de entorno. Ollama local, Qwen2.5:7b, BGE-M3, timeout 120 s, temperatura 0, top-k 5, máximo 14 chunks, ventana 10240, salida 1400, reserva 256, estimación Qwen2 con respaldo UTF-8, expansión de 2 unidades y máximo 12 añadidos, puntuación mínima 0.
- Qdrant local en puerto 6333. Colección normativa, vector sin nombre de dimensión 1024, Cosine, 1 shard, índices keyword de version_id, family_id y categoria_id. Validador inicial exitoso con 565 puntos y cero discrepancias.
- SQLite integrity_check ok, foreign_key_check vacío. 565 chunks, 384 activos, 13 versiones, 12 activas, 257 trazas. SHA-256 de normativa.db al iniciar: `c5176b4f38dc5e2d8a4d042633dc531b0668ced1c1d22331673bd9fc7b24e3e8`.
- Reglamento 2019 Acuerdo 01-021 inactivo (181 chunks). Reglamento 2021 Acuerdo 01-026 activo (210 chunks). Ollama confirmó Qwen2.5:7b, BGE-M3 y Qwen3:8b instalados.
- La indexación original pasa `chunk.texto` a /api/embed en lotes de 16 y usa get_text_embedding de LlamaIndex como respaldo. Ollama aplica su valor predeterminado de truncamiento en el lote. No se serializan metadatos aparte para BGE-M3. Algunos rótulos ya existen en el texto.
