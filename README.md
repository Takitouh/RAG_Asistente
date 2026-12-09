# NORMATIVA-TG UTS · línea v1.1.0

Prototipo académico de la **Universitaria Tecnológica de Santander (UTS)** para consultar el Reglamento de Trabajo de Grado y sus documentos complementarios en lenguaje natural. El asistente explica lo que puede respaldar, muestra citas con ubicación y se abstiene si la evidencia es insuficiente. Su orientación puede omitir disposiciones o interpretar mal sus condiciones. Las decisiones corresponden a las instancias institucionales.

[Abrir el aplicativo](https://colombiandev.software/) · [Manual de usuario](entrega_academica_final_fdc125/10_Manual_usuario.md) · [Mapa de anexos](entrega_academica_final_fdc125/Mapa_definitivo_anexos.md)

La rama de entrega contiene el código funcional correspondiente a `fa3d073`. El candidato `a13b6db` es la referencia del banco formal. El tag `v1.0.0` identifica la primera versión histórica; los manifiestos de paquetes aún conservan ese número. La disponibilidad del sitio no identifica el código ni la imagen instalados en el servidor. [Control de versiones](entrega_academica_final_fdc125/06_Pruebas_tecnicas/Control_de_versiones.md).

## Arquitectura y corpus

React, TypeScript y Vite implementan el chat y el panel de administración. FastAPI sirve el frontend compilado, la API y los PDF autorizados. Ollama ejecuta BGE-M3 para generar embeddings; Qdrant aporta el índice vectorial; SQLite conserva el texto, los metadatos, las versiones y las trazas. El motor combina recuperación semántica y léxica, selecciona evidencia y construye las citas con los metadatos registrados.

El catálogo agrupa documentos en categorías y familias. Cada familia admite una versión activa, procesada y aprobada. Una consulta puede recuperar varias familias complementarias, con filtros por `version_id` y sin mezclar versiones activas e históricas de una familia. El corte evaluado incluía el Reglamento de 2021, dos procedimientos y nueve formatos autorizados. El Reglamento de 2019 quedó inactivo en ese corte.

La generación aplica inversión de dependencias. El protocolo [`LLMProvider`](src/normativa/generation/providers.py) define el contrato que consume el generador. Ollama, Gemini y OpenRouter implementan ese contrato, y la fábrica selecciona el adaptador por configuración. El servicio RAG puede recibir el proveedor y conserva el flujo común de recuperación, validación y citación. [Arquitectura y diagramas](entrega_academica_final_fdc125/05_Arquitectura_y_diagramas/README.md) · [Abstracción de proveedores](entrega_academica_final_fdc125/Justificacion_arquitectura_desacoplada.md).

## Instalación local con Ollama

Requisitos: Python 3.12, uv, Node.js 20, npm, Docker Compose y Ollama. Para procesar PDF escaneados, instale Tesseract con soporte para español. Prepare copias autorizadas y coherentes de SQLite, los PDF y la colección Qdrant, o cargue el corpus por el panel antes de consultar.

```sh
uv sync --python 3.12 --locked --no-dev
npm --prefix frontend ci
npm --prefix frontend run build
test -e .env || install -m 600 .env.example .env
docker compose up -d qdrant
ollama pull bge-m3
ollama pull qwen2.5:7b
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:7b EMBED_MODEL=bge-m3 \
  uv run --locked --no-dev uvicorn normativa.api.main:app --host 127.0.0.1 --port 8000
```

Inicie `ollama serve` en otra terminal si Ollama está detenido. Ajuste rutas, colección y clave administrativa en la configuración privada. Abra `http://127.0.0.1:8000/` y verifique `/health` y `/api/versions/active`. [Manual técnico](entrega_academica_final_fdc125/09_Manual_tecnico.md) · [Prueba acotada con Ollama](docs/cierre_academico_fdc125/02_Prueba_funcional_Ollama.md).

## Proveedores generativos

| Proveedor | Configuración de referencia | Credencial |
| --- | --- | --- |
| Ollama | `LLM_PROVIDER=ollama`, `LLM_MODEL=qwen2.5:7b` | Ejecución local |
| Gemini | `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.1-flash-lite` | `GOOGLE_API_KEY` en el backend |
| OpenRouter | `LLM_PROVIDER=openrouter`, modelo explícito compatible con el contrato | `OPENROUTER_API_KEY` en el backend |

Para Gemini, configure la clave en el entorno privado y cambie las dos variables de generación. BGE-M3 permanece en Ollama y se reutiliza el índice compatible. Los proveedores externos reciben la consulta y los fragmentos seleccionados. El historial externo permanece deshabilitado por defecto mediante `CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY=false`. Solo se validó la contextualización externa con `gemini-3.1-flash-lite` y casos controlados. Los demás perfiles usan el modo conservador en consultas ordinarias.

## Docker

[Dockerfile](Dockerfile) compila React y empaqueta el frontend con FastAPI. [docker-compose.yml](docker-compose.yml) inicia Qdrant para desarrollo local. El [perfil Docker Compose](docker-compose.prod.yml) incluye la aplicación, Qdrant y Ollama, con volúmenes persistentes y la aplicación ligada a loopback. El proxy o túnel HTTPS se configura por separado.

Para preparar una instalación autorizada, configure el origen HTTPS y la credencial administrativa de forma privada, confirme los volúmenes del corpus y use:

```sh
docker compose -f docker-compose.prod.yml config -q
docker compose -f docker-compose.prod.yml build app
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml exec ollama ollama pull bge-m3
# Cuando el proveedor elegido sea Ollama:
docker compose -f docker-compose.prod.yml exec ollama ollama pull qwen2.5:7b
```

Para una instalación existente, identifique el proyecto Compose, la imagen, el proxy y sus volúmenes antes de aplicar la guía. [Instalación, respaldo y restauración](entrega_academica_final_fdc125/09_Manual_tecnico.md) · [Despliegue y verificación](entrega_academica_final_fdc125/12_Despliegue_y_configuracion/README.md).

## Pruebas y evidencias públicas

El candidato registró 498 pruebas backend y 52 frontend aprobadas en las suites archivadas. El ensayo local posterior con Ollama cubrió una consulta y verificó su cita. El banco formal de Gemini registró 14 casos que cumplen, 10 parciales y 6 que no cumplen, según el dictamen preliminar. A19 y R11 siguen pendientes de revisión normativa. Para pruebas de desarrollo, use `uv sync --locked`, `npm --prefix frontend ci` y almacenamiento documental aislado. Los comandos `uv run --locked pytest -q -ra` y `npm --prefix frontend test` ejecutan las suites; las integraciones opcionales requieren sus servicios de ensayo.

| Documentación | Enlaces |
| --- | --- |
| Análisis y diseño | [Especificación e historias de usuario](docs/entrega_final/01_analisis_y_especificacion.md), [paquete de diseño original](docs/entrega_final/02_paquete_diseno.md), [diagramas actuales](entrega_academica_final_fdc125/05_Arquitectura_y_diagramas/README.md) |
| Manuales | [Técnico](entrega_academica_final_fdc125/09_Manual_tecnico.md), [usuario](entrega_academica_final_fdc125/10_Manual_usuario.md) |
| Anexos | [Mapa definitivo](entrega_academica_final_fdc125/Mapa_definitivo_anexos.md), [inventario de productos](entrega_academica_final_fdc125/15_Inventario_anexos_y_productos.md), [trazabilidad F-DC-124](docs/cierre_academico_fdc125/01_Matriz_trazabilidad_FDC124.md) |
| Evidencias públicas | [Procesamiento documental](entrega_academica_final_fdc125/03_Informe_procesamiento_documental.md), [pruebas técnicas](entrega_academica_final_fdc125/06_Pruebas_tecnicas/README.md), [registro de capturas](entrega_academica_final_fdc125/11_Capturas/README.md) |
| Cierre | [Referencias F-DC-125](docs/cierre_academico_fdc125/04_Referencias_FDC125.md), [licencias](docs/cierre_academico_fdc125/03_Inventario_licencias.md), [diagnóstico VPS](docs/cierre_academico_fdc125/05_Diagnostico_VPS.md) |

Los documentos y registros de acceso restringido se entregan por el canal institucional.
