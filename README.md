# NORMATIVA-TG UTS 1.0.0

Prototipo académico de consulta orientativa del Reglamento de Trabajo de Grado de las Unidades Tecnológicas de Santander y sus documentos complementarios. La configuración estable usa el Reglamento de 2021 y las versiones complementarias autorizadas. El Reglamento de 2019 se conserva como histórico.

FastAPI y React sirven el chat y el panel administrativo. BGE-M3 genera los embeddings en Ollama. Qdrant recupera evidencia y SQLite verifica el texto, las versiones y los metadatos que se usan para construir citas con página y enlace al PDF. El motor registra trazas de consulta y aplica el contrato generativo `legacy`.

## Instalación y arranque

Requisitos: Python 3.12 con `uv`, Node.js 20, npm, Docker con Compose y Ollama. La carga con OCR requiere Tesseract con soporte para español. Antes de consultar, disponer de SQLite, los PDFs y la colección Qdrant correspondientes al mismo corpus autorizado. Una instalación vacía requiere importar el corpus o restaurar sus copias autorizadas. La distribución de código se entrega por separado de esos datos.

Desde la raíz del proyecto, instalar y compilar:

```sh
uv sync --python 3.12 --locked --no-dev
npm --prefix frontend ci
npm --prefix frontend run build
test -e .env || install -m 600 .env.example .env
```

En `.env`, configurar las rutas y, si se usa el panel, una clave administrativa propia. Iniciar Ollama si todavía no está activo. Comprobar que el montaje de Qdrant apunta al almacenamiento autorizado antes de iniciar o reutilizar el servicio.

```sh
ollama pull bge-m3
docker compose up -d qdrant
```

Iniciar FastAPI con el proveedor elegido y abrir `http://127.0.0.1:8000/`. La guía de producción cubre HTTPS, volúmenes existentes y el proxy. [Manual técnico](docs/entrega_final/07_manual_tecnico.md) · [Guía de producción](docs/iteracion_02/04_interfaz_seguridad_despliegue/05_despliegue_produccion.md)

## Proveedores generativos

| `LLM_PROVIDER` | `LLM_MODEL` de referencia | Credencial de backend |
|---|---|---|
| `ollama` | `qwen2.5:7b` | — |
| `gemini` | `gemini-3.1-flash-lite` | `GOOGLE_API_KEY` |
| `openrouter` | ID de modelo explícito | `OPENROUTER_API_KEY` |

**Gemini 3.1 Flash-Lite es el proveedor seleccionado para el despliegue.** El repositorio conserva Ollama como valor predeterminado. Guardar `GOOGLE_API_KEY` en el `.env` privado de FastAPI y arrancar el perfil seleccionado:

```sh
LLM_PROVIDER=gemini LLM_MODEL=gemini-3.1-flash-lite uv run --locked --no-dev uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

Para usar la alternativa local:

```sh
ollama pull qwen2.5:7b
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b uv run --locked --no-dev uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

Los tres perfiles requieren BGE-M3 en Ollama. En modalidad externa, el proveedor recibe la pregunta y los pasajes seleccionados del corpus autorizado. Gemini y Ollama se evaluaron con 30 consultas reales por perfil. OpenRouter se comprobó con respuestas simuladas y requiere un ID de modelo explícito al configurarlo. [Configuración, pruebas y condiciones de uso](docs/iteracion_02/03_motor_rag/23_proveedores_generativos.md)

## Verificación y evidencia académica

En el repositorio completo, instalar los grupos de desarrollo con `uv sync --locked` para ejecutar las pruebas:

```sh
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b uv run --locked pytest -q -ra
npm --prefix frontend test
npm --prefix frontend run build
PYTHONPATH=. uv run --locked python scripts/validate_qdrant_chunks.py
PYTHONPATH=. uv run --locked python scripts/indexar_contextual.py --verify-only
```

La aplicación es orientativa. Puede recuperar evidencia incompleta, omitir información disponible o producir una respuesta que el contrato rechace. La validez de un enlace al PDF acredita la procedencia de la cita. El respaldo de cada afirmación requiere cotejo con el pasaje. En la validación definitiva, la revisión preliminar por IA calificó como correctas 15/30 respuestas de Gemini y 7/30 de Ollama. La revisión sustantiva humana está pendiente. El banco histórico de 30 preguntas se conserva por separado. [Informe de validación](docs/iteracion_02/05_validacion_documentacion/11_validacion_tecnica_definitiva.md) · [Notas de versión](docs/entrega_final/11_notas_version_1_0_0.md) · [CHANGELOG](CHANGELOG.md). [Arquitectura del flujo RAG](docs/iteracion_02/03_motor_rag/02_flujo_rag_proveedor.md) · [Consolidación y limitaciones de 1.0.0](docs/iteracion_02/03_motor_rag/24_consolidacion_1_0.md)
