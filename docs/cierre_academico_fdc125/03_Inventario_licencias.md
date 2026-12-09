# Inventario breve de licencias

Comprobación del 9 de diciembre de 2026 para el compromiso ético de la propuesta. Las versiones de bibliotecas se cotejaron con `uv.lock`, `frontend/package-lock.json` y los metadatos instalados. Las licencias de modelos y componentes se contrastaron con sus distribuidores. El inventario cubre los componentes principales y distingue software, pesos de modelos y servicios.

| Componente | Versión o variante | Licencia y evidencia |
| --- | --- | --- |
| Python y SQLite | Python 3.12. SQLite 3.45.1 en el entorno probado | Licencia PSF para Python. SQLite declara dominio público. [Python 3.12](https://docs.python.org/3.12/license.html), [SQLite](https://www.sqlite.org/copyright.html). |
| uv | Gestor del proyecto | MIT o Apache-2.0. [Proyecto uv](https://github.com/astral-sh/uv#license). |
| FastAPI, LlamaIndex y Pydantic Settings | 0.143.0, 0.14.25, con adaptador Ollama 0.10.0, y 2.15.0 | MIT. Metadatos de las distribuciones fijadas. |
| HTTPX y Uvicorn | 0.28.1 y 0.54.0 | BSD-3-Clause. Metadatos de las distribuciones fijadas. |
| Qdrant y cliente Python | Imagen declarada `qdrant/qdrant:latest`. Cliente 1.19.1 | Apache-2.0. La etiqueta de imagen es mutable. [Licencia de Qdrant](https://github.com/qdrant/qdrant/blob/master/LICENSE). |
| Ollama | 0.24.0 en el ensayo local | MIT para el motor. [Licencia de Ollama](https://github.com/ollama/ollama/blob/main/LICENSE). |
| Qwen2.5:7b | Variante Ollama Q4_K_M. Digest local `845dbda0ea48…` | Apache-2.0 para este modelo. [Ficha y licencia de la variante 7B](https://ollama.com/library/qwen2.5:7b). |
| BGE-M3 | `bge-m3:latest`, digest local `790764642607…` | MIT en la ficha de pesos de BAAI. [Modelo original](https://huggingface.co/BAAI/bge-m3), [distribución Ollama](https://ollama.com/library/bge-m3). |
| pdfplumber, Tesseract, pytesseract y pypdfium2 | 0.11.10, 5.3.4 en la estación, 0.3.13 y 5.14.0 | MIT para pdfplumber. Apache-2.0 para Tesseract y pytesseract. pypdfium2 declara BSD-3-Clause, Apache-2.0 y licencias de dependencias incluidas. [Tesseract](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE). |
| React, React DOM, React Router, Vite y Tailwind CSS | 18.3.1, 18.3.1, 6.30.6, 5.4.21 y 3.4.19 | MIT. Metadatos de paquetes npm fijados. |
| TypeScript y Lucide React | 5.9.3 y 0.460.0 | Apache-2.0 e ISC, respectivamente. Metadatos npm fijados. |
| Pytest y Vitest | 9.1.1 y 2.1.9 | MIT. Metadatos instalados. |
| Docker Engine, Docker Compose y Node.js | Engine 29.10.1 y Compose v5.8.1 en la estación. Node 20 en Dockerfile | Apache-2.0 en Moby y Compose. Node.js declara MIT para el proyecto y avisos de terceros. Docker Desktop se rige por sus condiciones de suscripción si se usa. [Moby](https://github.com/moby/moby/blob/master/LICENSE), [Compose](https://github.com/docker/compose/blob/main/LICENSE), [Node.js](https://github.com/nodejs/node/blob/v20.x/LICENSE), [Docker Desktop](https://docs.docker.com/subscription-billing/desktop-license/). |
| Gemini API y OpenRouter | Gemini 3.1 Flash-Lite en el banco. OpenRouter como adaptador | Servicios con términos propios. El uso de un nivel gratuito no concede una licencia abierta de los pesos. [Gemini API](https://aistudio.google.com/docs/terms), [OpenRouter](https://openrouter.ai/terms). |

Las licencias identificadas para el motor y los pesos locales permiten su uso en el prototipo. Una redistribución requiere conservar los avisos y cumplir las condiciones de cada componente. El inventario cubre componentes principales y queda separado del licenciamiento completo de una imagen ensamblada. El repositorio propio carece de un archivo de licencia identificado en la raíz. La accesibilidad de GitHub no otorga por sí sola licencia de reutilización del código del proyecto. Los PDF oficiales y el material institucional se rigen por su procedencia y canal de entrega.
