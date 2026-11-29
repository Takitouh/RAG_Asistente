# Proveedores generativos para el cierre del motor

`feature/external-llm-providers` parte de `main@9301735`. Ollama y `qwen2.5:7b` siguen siendo los valores predeterminados de la entrega académica. Gemini y OpenRouter se seleccionan explícitamente desde el backend para una modalidad independiente. El cambio se limita al proveedor generativo, sus métricas y la comunicación de errores. BGE-M3 continúa en Ollama local para producir el vector de cada consulta. Qdrant, SQLite, la autorización de fuentes, S1, las instrucciones normativas y la validación legacy siguen en el flujo compartido.

## Modelos y configuración

| Proveedor | `LLM_PROVIDER` | `LLM_MODEL` | Credencial de backend |
|---|---|---|---|
| Ollama | `ollama` | `qwen2.5:7b` | — |
| Google AI Studio | `gemini` | `gemini-3.1-flash-lite` | `GOOGLE_API_KEY` |
| OpenRouter | `openrouter` | `liquid/lfm-3-1.7b:free` | `OPENROUTER_API_KEY` |

El catálogo oficial de Google muestra entrada y salida de texto gratuitas en el nivel estándar gratuito de Gemini 3.1 Flash-Lite. El catálogo público de OpenRouter lista el ID exacto de LFM3 con precio de entrada y salida cero y soporte de `response_format` y `structured_outputs`. Es candidato de compatibilidad para una primera prueba. Su disponibilidad y cuota dependen de la plataforma y de la cuenta. Las fichas y catálogos sirven para verificar la selección. [Precios Gemini](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite) · [Esquema Gemini](https://ai.google.dev/api/generate-content) · [Catálogo OpenRouter](https://openrouter.ai/api/v1/models) · [Ficha LFM3](https://openrouter.ai/liquid/lfm-3-1.7b:free) · [Límites OpenRouter](https://openrouter.ai/docs/api/reference/limits)

Desde la raíz, copiar `.env.example` a `.env` si aún no existe, preservar la configuración local de SQLite y Qdrant y editar la clave del proveedor elegido en el archivo ignorado por Git. Para usar el perfil Compose, las mismas variables se pasan al servicio `app`. El usuario conserva el control del proyecto de AI Studio y de la clave de OpenRouter.

```sh
chmod 600 .env
npm --prefix frontend run build

# Elegir un comando por ejecución.
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b RAG_GENERATION_CONTRACT=legacy RAG_VERIFICATION_ENABLED=false uv run --offline --no-sync uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
LLM_PROVIDER=gemini LLM_MODEL=gemini-3.1-flash-lite RAG_GENERATION_CONTRACT=legacy RAG_VERIFICATION_ENABLED=false uv run --offline --no-sync uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
LLM_PROVIDER=openrouter LLM_MODEL=liquid/lfm-3-1.7b:free RAG_GENERATION_CONTRACT=legacy RAG_VERIFICATION_ENABLED=false uv run --offline --no-sync uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

En cada ejecución, abrir `http://127.0.0.1:8000/`. Para comparar proveedores con una pregunta y un conjunto fijo de fuentes autorizadas, el diagnóstico acepta `manual` con los mismos IDs de chunk. Usar `rag` para recuperar automáticamente. El ejecutor institucional histórico `scripts/evaluar_banco.py` conserva su requisito de Ollama y configuración A.

```sh
umask 077
mkdir -p data/diagnosticos/proveedores
LLM_PROVIDER=gemini LLM_MODEL=gemini-3.1-flash-lite PYTHONPATH=. .venv/bin/python scripts/diagnosticar_rag.py --salida data/diagnosticos/proveedores/gemini.json rag 'Consulta autorizada'
```

## Transporte y límites

- Gemini usa `generateContent`, instrucción de sistema separada y `responseJsonSchema`. OpenRouter usa `chat/completions` con `json_schema` estricto y enrutamiento limitado a endpoints compatibles. Exige un ID explícito, desactiva fallbacks de endpoint y excluye el router automático y los modificadores de modelo, incluido `:online`. Los dos adaptadores envían únicamente mensajes de texto y esquema.
- Se aplican la ventana y la reserva de salida de A. En los adaptadores externos, la selección estima en bytes UTF-8 y reserva el espacio del esquema. Puede entregar menos fragmentos que el contador BPE de Ollama. El límite de salida se envía al proveedor y el uso reportado se comprueba antes de aceptar la respuesta. Gemini incluye los tokens de razonamiento reportados en el total de salida. Un límite excedido, generación incompleta o sobre incompatible produce un error técnico.
- La traza registra proveedor y modelo configurados y, cuando se informan, el modelo y backend efectivos, el motivo de terminación y los tokens. El diagnóstico captura los cuerpos sin headers de autenticación, errores crudos remotos ni razonamiento interno. HTTP 429 expresa cuota, HTTP 504 timeout y HTTP 503 distingue por código la respuesta inválida y la indisponibilidad del proveedor. El chat muestra un mensaje específico.
- El servicio externo recibe la pregunta y los pasajes autorizados seleccionados. Su uso institucional requiere el alcance aprobado y la revisión de las condiciones de datos y cuotas de la cuenta. Google declara uso de datos para mejorar sus productos en el nivel gratuito. La ficha de LFM3 advierte que Liquid puede conservar y usar las entradas y salidas para entrenamiento. El catálogo confirma capacidad de formato. La fidelidad y el comportamiento de la cuenta se comprueban mediante las pruebas posteriores del usuario.

## Archivos

Los adaptadores se encuentran en `src/normativa/generation/external.py`. La integración utiliza `providers.py`, `generator.py`, `rag_service.py`, `config.py` y el ejecutor `scripts/diagnosticar_rag.py`. La configuración de inicio está en `.env.example` y `docker-compose.prod.yml`. La API y el chat usan `src/normativa/api/query.py` y `frontend/src/hooks/useChat.ts`. Las pruebas corresponden a `tests/test_external_providers.py`, `tests/test_etapa3_rag.py` y `frontend/src/tests/useChat.test.ts`.

## Verificación

| Comprobación | Resultado |
|---|---|
| Pytest dirigido con `RUN_OLLAMA_INTEGRATION=1` | 57 aprobadas. Se ejecutó la integración real con Ollama y dos versiones de un corpus sintético. Advertencia de deprecación de Starlette. |
| Repetición de pruebas de proveedores y diagnóstico tras ajustar la protección de las matrices históricas | 25 aprobadas. Los proveedores externos se simularon. |
| `npm --prefix frontend test` | 31 aprobadas en 5 archivos. Advertencias de React Router. |
| `npm --prefix frontend run build` | Compilación TypeScript y Vite completadas. |
| `PYTHONPATH=. .venv/bin/python scripts/validate_qdrant_chunks.py` | 565 chunks y 565 puntos, cero discrepancias. |
| `PYTHONPATH=. .venv/bin/python scripts/indexar_contextual.py --verify-only` | 565 puntos verificados, cero pendientes. |
| `git diff --check` | Sin incidencias. |

Comando de la regresión de backend utilizada:

```sh
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b RUN_OLLAMA_INTEGRATION=1 .venv/bin/python -m pytest -q -ra tests/test_external_providers.py tests/test_etapa3_rag.py tests/test_etapa3_diagnostico.py tests/test_documentary_metadata.py tests/test_etapa3_expansion_estructural.py tests/test_evaluar_banco.py
```

La comprobación con credenciales de cuenta, las cuotas efectivas y la validación institucional externa quedan para la ejecución del usuario.
