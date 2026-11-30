# Historial de cambios

## 1.0.0 — Entrega preparada para revisión final

### Funcionalidades

- Chat orientativo sobre el Reglamento de Trabajo de Grado de 2021 y los documentos complementarios autorizados. Las respuestas muestran citas con documento, versión, página y acceso al PDF.
- Panel administrativo para registrar, procesar, revisar y activar versiones documentales, con autenticación y acceso controlado a PDF. El Reglamento de 2019 queda archivado como histórico inactivo.
- Recuperación híbrida con BGE-M3, Qdrant, SQLite y expansión estructural S1. Se conservan los metadatos de las unidades normativas y los filtros por versión. Las citas se resuelven a partir de fragmentos recuperados.
- Interfaz generativa común con Ollama, Gemini y OpenRouter. Gemini 3.1 Flash-Lite fue seleccionado para despliegue. Ollama con Qwen2.5:7b es la alternativa local y el valor predeterminado. OpenRouter cuenta con pruebas simuladas.
- Contrato generativo `legacy` y distinción entre abstención, rechazo del contrato, indisponibilidad, cuota y timeout. Las trazas permiten diagnosticar el origen y la evidencia de cada respuesta.

### Decisiones y validación

- Los perfiles experimentales quedan desactivados en la configuración estable. El código y las evidencias históricas se conservan para reproducir la investigación.
- Se ejecutaron las mismas 30 preguntas con Gemini y Ollama, con un primer intento por caso. La revisión preliminar por IA obtuvo 15/30 y 7/30 respuestas correctas, respectivamente. Los campos de revisión humana se conservan vacíos.
- El paquete de distribución incluye código y documentación operativa. El corpus autorizado y el paquete de revisión académica se gestionan por separado.

[Notas de versión y publicación](docs/entrega_final/11_notas_version_1_0_0.md) · [Informe de validación](docs/iteracion_02/05_validacion_documentacion/11_validacion_tecnica_definitiva.md)
