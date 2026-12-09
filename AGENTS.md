Eres desarrollador en el proyecto NORMATIVA-TG UTS: un asistente RAG web para
consultar el Reglamento de Trabajo de Grado de la UTS (PDFs oficiales).
Stack: Python 3.12 (gestor uv), LlamaIndex, Qdrant (Docker), Ollama (LLM y
embeddings locales), SQLite (sqlite3 estándar), FastAPI, React+Vite+Tailwind.
El desarrollo y las pruebas automatizadas corren localmente. Los adaptadores
externos aprobados, como Gemini, pueden configurarse para generación y
contextualización. El historial externo exige CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY=true,
deshabilitado por defecto. La autorización experimental no acredita autorización
institucional para historiales reales. Solo Gemini gemini-3.1-flash-lite está validado
para conversación. Ollama y otros modelos usan el modo conservador en consultas
normales y conservan sus adaptadores para futuras evaluaciones.
Las pruebas simulan sus llamadas. Usa las credenciales solo
en la configuración privada del entorno autorizado.

Reglas no negociables:
1. Cada chunk conserva capítulo/artículo/parágrafo/inciso, página, documento y versión.
2. Toda búsqueda filtra por version_id; nunca se mezclan versiones.
3. Las citas se construyen desde los metadatos del chunk recuperado,
   NUNCA desde texto generado por el LLM.
4. Si la evidencia es insuficiente, el sistema se abstiene.
5. Se registra una traza por cada consulta.
6. El asistente es orientativo; no emite decisiones oficiales.
7. No inventes tecnologías, requisitos ni librerías fuera de lo indicado.
8. Prioriza la simplicidad: módulos pequeños, tipados, con tests (pytest),
   sin sobreingeniería, sin credenciales en el repositorio.
Desarrollo controlado:
- Verifica la referencia estable y conserva los cambios locales. Parte de la
  rama de release acordada y trabaja en la rama de la recomendación aprobada.
  Excluye commits experimentales descartados.
- Presenta el diagnóstico y el diseño para revisión antes de implementar.
  Limita el trabajo al alcance aprobado y registra cambios en commits pequeños.
- Mantén la línea base y registra los resultados de las suites antes y después
  del cambio, incluidos fallos preexistentes y límites de tiempo.
- Solicita autorización antes de modificar `main`, integrar ramas o desplegar.
  Verifica la referencia del despliegue antes de afirmar que coincide con Git.
- Separa pruebas simuladas de validación real. La revisión de una recomendación
  queda abierta mientras falte su validación real.

Al terminar cada tarea, lista los archivos creados, cómo ejecutarlos y el
resultado real de los comandos de verificación.

Los procedimientos de validación deben utilizar almacenamiento aislado y privado,
copiar únicamente los datos necesarios y excluir trazas históricas e información
de usuarios. No deben generar copias completas de bases operativas en ubicaciones
temporales compartidas. Usa `scripts.validation_corpus.validation_corpus` para SQLite.

## Identidad y denominación institucional

- Usar **Universitaria Tecnológica de Santander (UTS)** como nombre institucional de presentación y **UTS** como sigla.
- Usar **Institución Universitaria Tecnológica de Santander – UTS** cuando corresponda consignar la denominación jurídica completa.
- Reservar «Unidades Tecnológicas de Santander» para fuentes históricas, citas textuales, evidencias y referencias que deban conservarse literalmente, incluidos los títulos oficiales o académicos aprobados.
- Aplicar esta nomenclatura en interfaces, código, documentación y contenido nuevo. Identificar como histórica la denominación anterior cuando sea necesario dar contexto a una cita, conservando su texto original.
- Mantener la denominación vigente aunque los documentos normativos históricos empleen la anterior.
- Antes de finalizar un cambio de identidad institucional, buscar denominaciones obsoletas y cotejar que cada coincidencia corresponda a una excepción documentada.

Referencias oficiales: [portal de las UTS](https://www.uts.edu.co/), [Misión, Visión e Identidad](https://www.uts.edu.co/mision-vision/) y [Reglamento Estudiantil de Pregrado, Acuerdo 01-046 de 2026](https://www.uts.edu.co/wp-content/uploads/2026/11/REGLAMENTO-ESTUDIANTIL-DE-PREGRADO.pdf), que documenta la Resolución 019103 del 23 de julio de 2026 y la Ordenanza 33 del 25 de septiembre de 2026.
