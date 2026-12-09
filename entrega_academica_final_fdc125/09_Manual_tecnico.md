# Manual técnico de NORMATIVA-TG UTS

Código funcional de referencia `fa3d073`, incluido en la rama de entrega pública. Candidato evaluado `a13b6db`. El prototipo de la Universitaria Tecnológica de Santander (UTS) integra FastAPI, React, SQLite, Qdrant y Ollama. LlamaIndex participa en la recuperación vectorial. El backend sirve el frontend compilado y expone API de consulta, gestión documental y entrega autorizada de PDFs. Las citas se componen desde metadatos de SQLite. La recuperación aplica filtros por versión. [Arquitectura editable y figuras](05_Arquitectura_y_diagramas/README.md).

## Instalación local

Requisitos del repositorio: Python 3.12 con uv, Node.js 20 con npm, Docker con Compose y Ollama. Para OCR, Tesseract y el idioma español. Use un checkout autorizado y un corpus preparado con SQLite, PDF y colección Qdrant correspondientes al mismo corte. La instalación vacía ofrece administración, pero requiere cargar o restaurar fuentes antes de la consulta normativa.

```sh
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
docker compose up -d qdrant
ollama pull bge-m3
ollama pull qwen2.5:7b
ollama list
uv run --locked uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

Inicie Ollama con `ollama serve` en otra terminal si el servicio está detenido. Abra `http://127.0.0.1:8000/`. Para desarrollo del frontend, ejecute `npm --prefix frontend run dev` y use el puerto impreso por Vite. Verifique `/health`, `/api/versions/active`, los recursos estáticos y, en un entorno autorizado, una cita y su PDF. `/health` comprueba la aplicación. Revise además los servicios internos.

## Entorno y proveedores

Tome `.env.example` como referencia. Use rutas privadas y un archivo ignorado por Git con acceso del operador. Para instalaciones con ejecución local completa:

```dotenv
APP_ENV=development
OLLAMA_BASE_URL=http://127.0.0.1:11434
QDRANT_URL=http://127.0.0.1:6333
QDRANT_COLLECTION=normativa
SQLITE_PATH=data/db/normativa.db
DATA_DIR=data
EMBED_MODEL=bge-m3
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5:7b
RAG_GENERATION_CONTRACT=legacy
RAG_VERIFICATION_ENABLED=false
CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY=false
```

| Variable o grupo | Uso |
| --- | --- |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `RAG_QUERY_TIMEOUT_SECONDS` | Selección de transporte y modelo generativo. Parámetros de tiempo de la solicitud y consulta. |
| `GOOGLE_API_KEY`, `OPENROUTER_API_KEY`, `ADMIN_API_KEY` | Secretos del backend. Configure únicamente la credencial externa del proveedor seleccionado y la administrativa cuando corresponda. |
| `CONTEXTUALIZATION_ENABLED`, `CONTEXTUALIZATION_PROVIDER`, `CONTEXTUALIZATION_MODEL`, `CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY` | Selección del perfil de conversación y permiso experimental de envío externo de historial. Deje el permiso de historial deshabilitado en operación ordinaria. |
| `EMBED_MODEL`, `RAG_*`, `QDRANT_COLLECTION` | Contrato de embeddings, recuperación, selección y generación. Conserve la configuración congruente con el índice. |
| `APP_ENV=production`, `PUBLIC_ORIGIN`, `ADMIN_SESSION_SECONDS`, `MAX_PDF_BYTES` | Perfil de seguridad, origen HTTPS exacto, duración de sesión y límite de carga. |

Gemini requiere `LLM_PROVIDER=gemini`, un modelo explícito como `gemini-3.1-flash-lite` y credencial privada. OpenRouter requiere `LLM_PROVIDER=openrouter`, ID explícito de modelo compatible con salida JSON estructurada y su credencial. Ambos usan `legacy` para generación normativa. OpenRouter no admite el verificador normativo. Ollama y los modelos distintos del perfil Gemini conversacional validado operan en modo conservador para consultas ordinarias. En los tres perfiles, BGE-M3 permanece en Ollama. [Arquitectura desacoplada](Justificacion_arquitectura_desacoplada.md).

## Gestión y consistencia del corpus

1. En `/admin`, seleccione la categoría y familia. Cargue el PDF oficial con código, versión y datos de procedencia.
2. Procese la versión. El perfil determina extracción textual u OCR y segmentación. Revise alertas, páginas, metadatos e informe técnico. Resuelva discrepancias de identidad y contraste con el original.
3. Apruebe la revisión conforme al procedimiento documental. Active la versión procesada y autorizada. SQLite protege una activa por familia.
4. Verifique el corpus público y las fuentes enlazadas. Use una colección aislada para comprobar correspondencia entre IDs de chunks y puntos con `scripts/validate_qdrant_chunks.py`. Mantenga juntos SQLite, PDF e índice al transferir un corte.

SQLite conserva categorías, familias, documentos, versiones, chunks y trazas. Qdrant mantiene los embeddings y payloads del mismo corpus. El histórico inactivo permanece disponible para gestión autorizada. Use `scripts.validation_corpus.validation_corpus` para ensayos con datos documentales y un Qdrant de ensayo separado.

## Imagen y operación remota

```sh
docker build -t normativa-tg:<identificador> .
docker compose -f docker-compose.prod.yml config -q
```

El Dockerfile compila React y lo incluye en la imagen de FastAPI. El perfil Compose local de producción define `app`, `qdrant` y `ollama`, con volúmenes separados y puerto de aplicación ligado a loopback. El proxy o túnel HTTPS está fuera de ese archivo. El repositorio ofrece también ejecución del backend Uvicorn gestionado en el host. Identifique el proceso real del VPS antes de elegir el procedimiento. Antes de una actualización autorizada, registre la imagen efectiva por ID o digest, la configuración efectiva y el estado de los volúmenes. Use la imagen evaluada y aprobada correspondiente. [Configuración y diagnóstico de solo lectura](12_Despliegue_y_configuracion/README.md).

Para cambiar solo el modelo, edite `LLM_PROVIDER` y `LLM_MODEL` en la configuración privada. Si usa Compose, compruebe que el archivo pasa ambas variables al servicio y ejecute `docker compose -f <compose-efectivo> up -d --no-deps --no-build --force-recreate app` en la ventana autorizada, con la referencia de imagen preservada. En Uvicorn, reinicie el servicio administrado para releer su entorno. Para Ollama, confirme que el nuevo modelo existe en el volumen correspondiente. Compruebe que el proceso nuevo tomó los valores esperados. Cambiar el generador conserva el índice mientras el modelo y el contrato de embeddings permanezcan iguales.

## Respaldo, restauración y reversión

Registre el SHA del código, ID de imagen y configuración de referencia. Durante una ventana coordinada, impida cambios documentales y capture un corte consistente. Use la API `.backup` de SQLite o una captura coordinada con el servicio detenido. Conserve por separado los PDF, snapshot o volumen consistente de Qdrant y la configuración necesaria, con acceso privado. Las trazas operativas pueden contener preguntas sensibles. Limite el acceso al respaldo y exclúyalas de cualquier evidencia académica.

Restaure primero en almacenamiento separado. Verifique `PRAGMA integrity_check`, referencias a PDF y sus huellas, IDs por versión y correspondencia de fragmentos con Qdrant. Pruebe aplicación, sesión, consulta y PDF en el entorno de restauración. Para revertir una actualización, restaure la configuración y la imagen anterior identificada y recree solo la aplicación cuando el esquema siga siendo compatible. Si hay migraciones incompatibles, restaure el corte coherente de datos con la aplicación detenida. Preserve los volúmenes hasta verificar el control. PENDIENTE: Acta o registro de restauración y reversión comprobadas en el VPS.

## Diagnóstico y seguridad

| Síntoma | Comprobación |
| --- | --- |
| HTTP 429 | Identifique el código `quota` del backend y el estado remoto registrado. Examine cuota, límite y `Retry-After` del proveedor en su consola autorizada. Distinga la limitación de la cuenta de las limitaciones locales del servicio. |
| HTTP 503 | Distinga indisponibilidad del proveedor, rechazo del contrato y saturación local a partir del código técnico y health checks. Un HTTP 200 remoto puede terminar en HTTP 503 de la aplicación si falla el contrato. Verifique Ollama, Qdrant y la conectividad privada del backend. |
| HTTP 504 | Compare los tiempos del proveedor, consulta y proxy. Revise el intento, manteniendo las trazas en acceso restringido. |
| Corpus vacío o cita que no abre | Verifique familias activas, estado de procesamiento, índices, huella de corpus, origen y ruta del PDF. Contraste página física con lo que muestra el visor. |
| Sesión u origen rechazado | Compruebe el origen HTTPS exacto, las cookies de sesión y la autenticación en el backend. Mantenga SQLite, Qdrant, Ollama y archivos privados fuera del acceso público. |

El sistema puede presentar omisiones, confundir regímenes normativos o devolver errores bajo un contrato estricto. El banco formal dejó hallazgos bloqueantes en A19 y R11. [Resultados y límites](06_Pruebas_tecnicas/README.md).
