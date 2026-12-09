# Evidencia de ejecución local

| Etapa | Configuración | Resultado registrado | Límites |
| --- | --- | --- | --- |
| 24 de noviembre, primera iteración. Evidencia Git `dd6991b`; referencia de entrega `v1.0.0` | FastAPI, Qdrant Docker, SQLite y Ollama con Qwen2.5:7b y BGE-M3. Corpus 2019 | 24 correctas y 6 parciales según el informe histórico. El F-DC-125 registra al menos una abstención incorrecta identificada después. Mediana informada 39,20 s; promedio 41,04 s | Rúbrica y corpus históricos. PENDIENTE: SHA de ejecución de esa ronda si se requiere atribuir a un árbol exacto. |
| 29 de noviembre, motor `f6b48e2` | Ollama 0.24.0, Qwen2.5:7b, BGE-M3, S1, `legacy`, 12 versiones autorizadas | 7 correctas, 15 parciales, 4 incorrectas y 4 errores técnicos según revisión preliminar. Mediana 18,97 s | Un intento por pregunta; recuperación y fragmentos enviados se distinguen en el registro. |
| Evaluación conversacional archivada en Git por `7a3d9f0` | Ollama local y casos contextualizados controlados | En el candidato fd8bdf4, un ensayo parcial detectó dos defectos de ambigüedad antes de recuperar evidencia; la comprobación extremo a extremo quedó bloqueada por acceso a servicios locales | La compatibilidad de generación ordinaria y la validación de un perfil conversacional son resultados distintos. |
| Referencia actual `fa3d073` | La fábrica conserva `ollama` y `qwen2.5:7b`; BGE-M3 y Qdrant pueden residir en el mismo equipo | Disponibilidad de la ruta constatada por inspección y pruebas archivadas con adaptadores simulados. El frontend compiló desde el checkout actual | PENDIENTE: Comprobación integral de la referencia actual con Qwen y BGE-M3 locales. |

Instalación local completa: configure `LLM_PROVIDER=ollama`, `LLM_MODEL=qwen2.5:7b`, `EMBED_MODEL=bge-m3`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`; mantenga `CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY=false`. Inicie Ollama, descargue ambos modelos con `ollama pull`, inicie Qdrant, prepare el corpus coherente y ejecute FastAPI desde la raíz. [Órdenes de instalación y verificación](09_Manual_tecnico.md).

En el perfil remoto demostrativo, el navegador accede por HTTPS; el servidor ejecuta recuperación e hidratación documental y envía la solicitud de generación al proveedor externo si se configura. En la alternativa local la inferencia generativa y la vectorial se ejecutan con Ollama.

**Fuentes** · `docs/entrega_final/04_informe_validacion_tecnica.md`, `docs/iteracion_02/05_validacion_documentacion/11_validacion_tecnica_definitiva.md`, `docs/iteracion_02/03_motor_rag/contexto_conversacional/validacion_real_ollama.md` y `src/normativa/generation/providers.py`.
