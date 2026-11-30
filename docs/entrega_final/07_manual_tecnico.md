# Manual Técnico del Sistema NORMATIVA-TG UTS
## Guía Integral de Instalación, Operación, Mantenimiento y Recuperación
**Proyecto:** NORMATIVA-TG UTS (F-DC-124 / F-DC-125)  
**Institución:** Unidades Tecnológicas de Santander (UTS)  
**Fecha de consolidación:** Noviembre de 2026  
**Perfil de Audiencia:** Ingenieros de Software, Administradores de Sistemas, Coordinadores de TI  

---

> Para la versión 1.0.0, usar la instalación del [README](../../README.md), el perfil de [proveedores](../iteracion_02/03_motor_rag/23_proveedores_generativos.md) y la [arquitectura vigente](../iteracion_02/03_motor_rag/02_flujo_rag_proveedor.md). El corpus operativo autorizado usa el Reglamento de 2021 y documentos complementarios. El Reglamento de 2019 permanece como histórico inactivo.

## 1. Descripción General y Arquitectura

**NORMATIVA-TG UTS** es una plataforma de software académico diseñada para resolver consultas en lenguaje natural sobre el Reglamento de Trabajo de Grado de las Unidades Tecnológicas de Santander. 

El sistema implementa una arquitectura **RAG (Retrieval-Augmented Generation)** con recuperación local y proveedor generativo configurable:
- **Base de datos vectorial:** Qdrant (en contenedor Docker, persistencia en disco).
- **Servidor de Modelos de Inteligencia Artificial:** Ollama ejecuta `bge-m3` para los tres perfiles. Gemini `gemini-3.1-flash-lite` se seleccionó para despliegue. Ollama `qwen2.5:7b` es la alternativa local y el valor predeterminado. OpenRouter se comprobó con respuestas simuladas.
- **Base de datos relacional y de auditoría:** SQLite 3 nativo (`data/db/normativa.db`).
- **Backend de Servicios REST:** FastAPI (Python 3.12, tipado Pydantic v2).
- **Frontend Web Interactivo:** React 18, Vite, TypeScript y Tailwind CSS.

---

## 2. Estructura del Repositorio de Código

```text
FastAPIProject2/
├── .bin/                        # Binarios auxiliares locales (ej. gestor uv)
├── data/                        # Datos y almacenamiento local persistente
│   ├── db/                      # Base de datos relacional SQLite
│   │   └── normativa.db         # Tablas: documents, versions, chunks, traces
│   ├── pdfs/                    # Archivos PDF originales confinados
│   ├── processed/               # Informes de extracción, logs de limpieza y JSONs
│   └── qdrant/                  # Almacenamiento físico del contenedor Qdrant
├── docs/                        # Documentación técnica del proyecto
│   └── entrega_final/           # Entregables técnicos formales y evidencias F-DC-125
│       ├── diagramas/           # Fuentes de diagramas arquitectónicos
│       ├── evidencias/          # Capturas reales de interfaces y comandos
│       ├── 01_analisis_y_especificacion.md
│       ├── 02_paquete_diseno.md
│       ├── 03_informe_procesamiento_ocr.md
│       ├── 04_informe_validacion_tecnica.md
│       ├── 05_validacion_versionamiento.md
│       ├── 06_pruebas_funcionales_seguridad.md
│       ├── 07_manual_tecnico.md
│       ├── 08_manual_usuario.md
│       ├── 09_documentacion_despliegue.md
│       ├── 10_informe_consolidado_fdc125.md
│       ├── resultados_30_preguntas.json
│       └── resultados_30_preguntas.csv
├── frontend/                    # Aplicación cliente web React
│   ├── src/                     # Código fuente TypeScript y componentes
│   ├── package.json             # Dependencias Node.js y scripts de build
│   └── vite.config.ts           # Configuración de empaquetado y proxy de desarrollo
├── scripts/                     # Scripts utilitarios y de automatización
│   ├── check_env.py             # Diagnóstico de recursos, Ollama y Qdrant
│   ├── parse_pdf.py             # Procesamiento manual de PDFs por consola
│   └── ejecutar_30_preguntas.py # Ejecutor histórico del banco RAG
├── src/normativa/               # Backend en Python (paquete modular)
│   ├── api/                     # Routers públicos y administrativos
│   ├── corpus/                  # SQLite, modelos relacionales y chunker jerárquico
│   ├── generation/              # Generador RAG, citas deterministas y abstención
│   ├── ingestion/               # Extractor híbrido, Tesseract OCR, cleaner y parser
│   ├── retrieval/               # Indexador y recuperador con filtro de versión
│   ├── tracing/                 # Registro y consulta de trazas de auditoría
│   └── config.py                # Ajustes centralizados mediante pydantic-settings
├── tests/                       # Pruebas automatizadas de backend con pytest
├── docker-compose.yml           # Definición de servicio local de Qdrant
├── pyproject.toml               # Configuración de dependencias Python
└── README.md                    # Guía rápida de referencia institucional
```

---

## 3. Requisitos de Infraestructura (Hardware y Software)

### 3.1. Requisitos de Hardware
- **Procesador (CPU):** Mínimo 4 núcleos x86_64 o ARM64 (recomendado 8 núcleos o superior).
- **Memoria RAM:** Mínimo 16 GB de RAM (para soportar simultáneamente el sistema operativo, Qdrant y la carga del modelo de 7B en memoria).
- **Almacenamiento:** Mínimo 20 GB de espacio libre en disco de estado sólido (SSD NVMe recomendado).
- **Aceleración Gráfica (Opcional pero muy recomendada):** GPU NVIDIA con al menos 6 GB a 8 GB de VRAM (soporte CUDA) o GPU Apple Silicon con memoria unificada. En CPU, la latencia depende del hardware y la carga. Gemini conserva el costo local de generar embeddings con BGE-M3. Los tiempos medidos figuran en el informe de validación.

### 3.2. Requisitos de Software
- **Sistema Operativo:** Linux (Ubuntu 22.04 LTS / Debian 12 o superior recomendado), macOS o Windows 11 con WSL2.
- **Python:** Versión 3.12 (gestionado mediante `uv` v0.5+).
- **Node.js:** Versión 20 (con gestor `npm`).
- **Docker Engine y Docker Compose:** Para la ejecución de Qdrant.
- **Tesseract OCR:** Paquete del sistema con datos del idioma español (`tesseract-ocr` y `tesseract-ocr-spa`).
- **Ollama:** Servicio en el sistema anfitrión. El entorno de validación usó Ollama 0.24.0.

---

## 4. Procedimiento de Instalación Paso a Paso

### 4.1. Instalación de Dependencias del Sistema (Linux Debian/Ubuntu)
```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-spa poppler-utils curl git
```

### 4.2. Instalación de Ollama y Descarga de Modelos Locales
1. Instalar Ollama:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ```
2. Descargar BGE-M3 para todos los perfiles. Ejecutar la segunda orden para la alternativa generativa local:
   ```bash
   ollama pull bge-m3
   ollama pull qwen2.5:7b
   ```
3. Verificar modelos disponibles:
   ```bash
   ollama list
   ```

### 4.3. Arranque de la Base de Datos Vectorial (Qdrant)
El servicio se define en `docker-compose.yml`. Confirmar previamente el volumen montado y disponer de SQLite, los PDF y la colección Qdrant del mismo corpus autorizado:
```bash
docker compose up -d qdrant
```
Verificar que responda en el puerto 6333:
```bash
curl http://localhost:6333/collections
```

### 4.4. Instalación de Dependencias del Backend (Python / uv)
El proyecto utiliza el gestor de paquetes de alto rendimiento `uv`:
```bash
# Sincronizar el entorno virtual determinista
uv sync --python 3.12 --locked --no-dev
```

### 4.5. Instalación y Compilación del Frontend (React)
```bash
cd frontend
npm ci
npm run build
cd ..
test -e .env || install -m 600 .env.example .env
```

---

## 5. Configuración de Variables de Entorno

El archivo `.env` en la raíz del proyecto define los parámetros de ejecución:

```env
# Perfil seleccionado para despliegue. Completar la clave en el backend.
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.1-flash-lite
GOOGLE_API_KEY=
OLLAMA_BASE_URL=http://localhost:11434
EMBED_MODEL=bge-m3

# Conectividad con Qdrant Vector DB
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=normativa

# Almacenamiento Relacional y Archivos
SQLITE_PATH=data/db/normativa.db
DATA_DIR=data

# Seguridad y Autenticación Administrativa
ADMIN_API_KEY=

# Configuración de producción
APP_ENV=production
PUBLIC_ORIGIN=
```

---

Para operación local, usar `LLM_PROVIDER=ollama` y `LLM_MODEL=qwen2.5:7b`. Para OpenRouter, configurar `LLM_PROVIDER=openrouter`, un ID de modelo explícito y `OPENROUTER_API_KEY`. Conservar las credenciales en el entorno privado de FastAPI. Las llamadas externas reciben la consulta y los pasajes recuperados del corpus autorizado.

## 6. Puesta en Marcha de los Servicios del Sistema

### Terminal 1: Servidor Ollama (si no corre como servicio de sistema)
```bash
ollama serve
```

### FastAPI con frontend compilado

Ejecutar desde la raíz con las variables de entorno del perfil elegido. En producción se sirve el frontend compilado y el proxy termina HTTPS. Configurar `PUBLIC_ORIGIN` con el origen HTTPS exacto y guardar `ADMIN_API_KEY` en el entorno privado.

```bash
uv run --locked --no-dev uvicorn normativa.api.main:app \
  --host 127.0.0.1 --port 8000 --workers 1 \
  --limit-concurrency 32 --no-proxy-headers --no-server-header
```

Verificar `/health`, la interfaz y los controles de acceso según la [guía de producción](../iteracion_02/04_interfaz_seguridad_despliegue/05_despliegue_produccion.md).

---

## 7. Referencia de la API REST del Sistema

### 7.1. Endpoints Públicos
- `GET /health`: Estado del servicio (`{"status": "ok"}`).
- `GET /api/versions/active`: Consulta la versión normativa global actualmente activa en el sistema.
- `POST /api/query`: Endpoint principal de consulta RAG.
  - **Entrada JSON:** `{"query": "¿Cuáles son las modalidades de grado?"}`
  - **Salida JSON:** `QueryResponse` con respuesta sintética, citas estructuradas, estado de abstención, disclaimer y latencia.

### 7.2. Endpoints Administrativos (Requieren Autenticación)
- `POST /api/admin/login`: Autentica credenciales administrativas y emite la cookie `admin_session`.
- `POST /api/admin/logout`: Invalida la sesión administrativa.
- `GET /api/admin/stats`: Métricas de control (versiones registradas, chunks, trazas).
- `GET /api/admin/versions`: Lista completa de versiones normativas en la base de datos.
- `POST /api/admin/documents`: Carga multipart/form-data de un archivo PDF oficial.
- `POST /api/admin/versions/{version_id}/process`: Inicia el pipeline de extracción, OCR y vectorización.
- `POST /api/admin/versions/{version_id}/review`: Registra la revisión humana (`approve` o `reject`).
- `POST /api/admin/versions/{version_id}/activate`: Activa en caliente una versión como normativa global activa.
- `GET /api/admin/versions/{version_id}/pdf`: Entrega el binario PDF confinado para visualización.
- `GET /api/admin/active-corpus`: Consulta el inventario autorizado activo.

---

## 8. Mantenimiento, Respaldos y Recuperación de Desastres

### 8.1. Respaldo de SQLite y PDF

Crear una copia SQLite consistente desde una conexión de solo lectura mediante el procedimiento del [cierre operativo](../iteracion_02/05_validacion_documentacion/09_cierre_operativo_seguridad.md). Guardar la copia y los PDF registrados con permisos de propietario y verificar su integridad en una ventana autorizada.

### 8.2. Respaldo y restauración de Qdrant

Identificar primero el almacenamiento montado por el contenedor en uso. Respaldar Qdrant junto con la copia correspondiente de SQLite y los PDF, conservar las dos colecciones y verificar las copias antes de preparar una restauración aislada. Los comandos dependen del proyecto de Compose y de sus montajes efectivos. [Cierre operativo de seguridad](../iteracion_02/05_validacion_documentacion/09_cierre_operativo_seguridad.md)

En la instancia restaurada, ejecutar los validadores de correspondencia sin escritura. Mantener el montaje operativo hasta comprobar que la restauración contiene las versiones y las dos colecciones esperadas.

---

## 9. Solución de Problemas Frecuentes (Troubleshooting)

| Síntoma / Error | Causa Probable | Solución Técnica Comprobada |
| :--- | :--- | :--- |
| **HTTP 503: "No se pudo conectar con Ollama"** | El servicio de Ollama no se encuentra en ejecución o fue detenido. | Ejecutar `ollama serve` en una terminal y verificar `curl http://localhost:11434/api/tags`. |
| **HTTP 503: "Fallo de conexión con Qdrant"** | El contenedor Docker de Qdrant no está iniciado. | Ejecutar `docker compose up -d` y verificar con `docker ps`. |
| **El chat indica: "Sin normativa activa"** | Ninguna versión tiene el campo `is_active = 1` en SQLite. | Comprobar que SQLite apunta al corpus autorizado, que el Reglamento de 2021 está activado y que su índice coincide con Qdrant. |
| **Respuesta muy lenta (> 60 segundos)** | La recuperación, la inferencia o el proveedor pueden contribuir a la demora. | Revisar los tiempos por fase. En Ollama con GPU, comprobar que el servicio detecte la GPU. |
| **Error en extracción: "TesseractNotFound"** | El paquete `tesseract-ocr` no está instalado en el sistema operativo anfitrión. | Instalar mediante `sudo apt-get install tesseract-ocr tesseract-ocr-spa`. |

## 10. Validación y límites de operación

Gemini y Ollama completaron 30 intentos cada uno con la configuración estable. La revisión preliminar por IA calificó como correctas 15 respuestas de Gemini y 7 de Ollama. El proveedor Gemini devolvió un HTTP 503 y el contrato rechazó cuatro salidas de Ollama. En Gemini el estimador conservador entregó menos fragmentos por consulta. El sistema puede omitir evidencia, interpretar mal excepciones o atribuir contenido a una versión equivocada en su redacción. Las citas permiten consultar el PDF y la revisión de su respaldo sigue siendo sustantiva.

El prototipo es orientativo. La revisión humana del banco está pendiente y la activación de un documento identifica el alcance técnico del corpus. [Informe de validación](../iteracion_02/05_validacion_documentacion/11_validacion_tecnica_definitiva.md) · [Notas de versión](11_notas_version_1_0_0.md)

---
*Fin del Documento 07 — Manual Técnico del Sistema.*
