# Auditoría inicial

La directora solicitó corregir el lenguaje y evidencia del chat en las actividades 2.3, 3.5 y 3.6, y preparar un despliegue de producción seguro y medible en 2.5, 3.7 y 3.9.

| Área | Situación inicial observada en el repositorio y equipo |
| --- | --- |
| Chat | La pregunta sugerida actualizaba el campo y disparaba una petición en el mismo clic. El aviso ya estaba junto al campo. Había datos técnicos en tarjetas y respuestas. |
| Documentos | La ruta pública usaba identificadores técnicos y comprobaba un directorio amplio. Podía entregar versiones almacenadas sin validar aprobación, identidad o activación pública. |
| Sesión | La clave de acceso se devolvía en el JSON y era el valor de la cookie. La aplicación y Compose tenían valores administrativos de desarrollo. |
| Producción | El código disponía de un build y un fallback general de estáticos. El servidor de Vite permitía todas las interfaces y hosts. La configuración anterior de Compose publicaba Qdrant de desarrollo y FastAPI de producción en todas las interfaces del host. |
| Equipo | Qdrant escuchaba en `0.0.0.0:6333` y `[::]:6333`. Ollama escuchaba en `127.0.0.1:11434`. Se observaron procesos Apache y cloudflared. La configuración local legible del túnel no permitió atribuirle el dominio ni determinar el upstream. |
| Corpus | SQLite y las dos colecciones tenían 565 fragmentos/puntos. Había 384 fragmentos activos, 13 versiones almacenadas, 12 activas y 259 trazas. El RTG 2021 contenía 74 artículos distintos. |

La observación de la directora identifica Vite en el despliegue anterior. La revisión se limitó a configuración, procesos y puertos locales y a una instancia HTTPS de ensayo. El estado actual del dominio y el destino del túnel quedan para verificación en el servidor que publica el sitio.

Capturas de referencia en `evidencias/capturas/antes-*.png`, realizadas con el build inicial y una copia de SQLite.
