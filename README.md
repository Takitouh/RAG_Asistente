# NORMATIVA-TG UTS 1.0.0

Prototipo académico de consulta orientativa del Reglamento de Trabajo de Grado de las Unidades Tecnológicas de Santander y sus documentos complementarios. La configuración estable usa el Reglamento de 2021 y las versiones complementarias autorizadas. El Reglamento de 2019 se conserva como histórico.

FastAPI y React sirven el chat y el panel administrativo. BGE-M3 genera los embeddings en Ollama. Qdrant recupera evidencia y SQLite verifica el texto, las versiones y los metadatos que se usan para construir citas con página y enlace al PDF. El motor registra trazas de consulta y aplica el contrato generativo `legacy`.

## Instalación y arranque local

Requisitos: Python 3.12 con `uv`, Node.js 20, npm, Docker con Compose y Ollama. La carga con OCR requiere Tesseract con soporte para español. Antes de consultar, disponer de SQLite, los PDFs y la colección Qdrant correspondientes al mismo corpus autorizado. Una instalación vacía requiere importar el corpus o restaurar sus copias autorizadas. La distribución de código se entrega por separado de esos datos.

Desde la raíz del proyecto:

```sh
uv sync --python 3.12 --locked --no-dev
npm --prefix frontend ci
npm --prefix frontend run build
test -e .env || install -m 600 .env.example .env
```

En `.env`, configurar las rutas y, si se usa el panel, una clave administrativa propia. Iniciar Ollama si todavía no está activo. Con la colección original ya preparada, comprobar el montaje de Qdrant antes de iniciar o reutilizar su servicio.

```sh
ollama pull bge-m3
ollama pull qwen2.5:7b
docker compose up -d qdrant
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b uv run --locked --no-dev uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

Abrir `http://127.0.0.1:8000/`. Para HTTPS, volúmenes existentes y el perfil de producción, consultar la guía operativa. [Manual técnico](docs/entrega_final/07_manual_tecnico.md) · [Guía de producción](docs/iteracion_02/04_interfaz_seguridad_despliegue/05_despliegue_produccion.md)

## Proveedores generativos

| `LLM_PROVIDER` | `LLM_MODEL` de referencia | Credencial de backend |
|---|---|---|
| `ollama` | `qwen2.5:7b` | — |
| `gemini` | `gemini-3.1-flash-lite` | `GOOGLE_API_KEY` |
| `openrouter` | `liquid/lfm-3-1.7b:free` | `OPENROUTER_API_KEY` |

Ollama es el perfil predeterminado de la entrega académica. Para una modalidad externa autorizada, seleccionar proveedor y modelo en el entorno del backend y guardar la clave en el `.env` privado. Por ejemplo, con los demás servicios preparados:

```sh
LLM_PROVIDER=gemini LLM_MODEL=gemini-3.1-flash-lite uv run --locked --no-dev uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

Los tres perfiles requieren BGE-M3 local. En modalidad externa, el proveedor recibe la pregunta y los pasajes seleccionados. Ollama se comprobó con inferencia local real y Gemini con consultas autorizadas. OpenRouter se comprobó con respuestas simuladas. [Configuración, pruebas y condiciones de uso](docs/iteracion_02/03_motor_rag/23_proveedores_generativos.md)

## Verificación y evidencia académica

En el repositorio completo, instalar los grupos de desarrollo con `uv sync --locked` para ejecutar las pruebas:

```sh
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b uv run --locked pytest -q -ra
npm --prefix frontend test
npm --prefix frontend run build
PYTHONPATH=. uv run --locked python scripts/validate_qdrant_chunks.py
PYTHONPATH=. uv run --locked python scripts/indexar_contextual.py --verify-only
```

La aplicación es orientativa. Puede recuperar evidencia incompleta, omitir información disponible o producir una respuesta que el contrato rechace. La validez de un enlace al PDF acredita la procedencia de la cita. El respaldo de cada afirmación requiere cotejo con el pasaje. El banco histórico de 30 preguntas corresponde a una etapa previa y se conserva como evidencia de esa etapa. [Arquitectura del flujo RAG](docs/iteracion_02/03_motor_rag/02_flujo_rag_proveedor.md) · [Consolidación y limitaciones de 1.0.0](docs/iteracion_02/03_motor_rag/24_consolidacion_1_0.md)
