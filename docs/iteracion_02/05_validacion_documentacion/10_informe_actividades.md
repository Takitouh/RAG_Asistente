# Informe de actividades y pendientes

Se consolidaron las versiones y sus fuentes, la discrepancia histórica de identidad, el cotejo independiente de los 74 artículos y las matrices de procedimientos y formatos. Los dos bancos de evaluación y los instrumentos de usabilidad quedan listos para que el usuario suministre y apruebe sus contenidos. Se actualizó la matriz de observaciones sin cerrar el problema de fidelidad, premisas y abstención.

| Verificación ejecutada | Resultado real |
| --- | --- |
| `.venv/bin/python scripts/cotejar_corpus_etapa5a.py --salida docs/iteracion_02/05_validacion_documentacion` desde la raíz | 13 versiones, 74 artículos, 150 unidades de procedimientos y formatos y 15 códigos en la matriz de referencias. Los 13 PDFs coinciden por SHA-256. El cotejo de artículos dejó cuatro alertas de texto o estructura. |
| `PYTHONPATH=. QDRANT_URL=http://127.0.0.1:1 .venv/bin/python -m pytest -q tests/test_evaluar_banco.py tests/test_etapa3_diagnostico.py` | 7 pruebas pasaron y se emitió una advertencia de dependencia. Se usó SQLite temporal, Qdrant en memoria y proveedor simulado. |
| Ejecutor con plantilla vacía de la directora | Código 2, rechazado antes de consultar los servicios. |
| `.venv/bin/python scripts/validate_qdrant_chunks.py` | 565 puntos íntegros y cero discrepancias. |
| `.venv/bin/python scripts/indexar_contextual.py --verify-only` | 565 puntos verificados y cero pendientes. |
| Huellas de solo lectura antes y después | SQLite y las dos colecciones coinciden. Se conservaron 565 fragmentos, 384 activos, 13 versiones, 12 activas, 74 artículos y 259 trazas. |

La configuración A sigue utilizando Qwen2.5:7b, BGE-M3, contrato legacy, embeddings originales y verificación adicional deshabilitada. El ejecutor nuevo utiliza el diagnóstico existente. La ejecución institucional, las sesiones con participantes, el despliegue público y el cierre de la quinta etapa quedan pendientes.

## Archivos y uso

- La carpeta de esta etapa contiene diez documentos de referencia, sus matrices en CSV, las plantillas en `plantillas/` y los registros en `evidencias/`.
- `scripts/cotejar_corpus_etapa5a.py` regenera cuatro CSV de cotejo. Si ya se empezaron a rellenar campos de revisión humana, usar un directorio nuevo con `--salida` y conservar la revisión en un archivo separado.
- `scripts/medir_integridad_corpus.py` reproduce el cálculo de huellas con `PYTHONPATH=. .venv/bin/python scripts/medir_integridad_corpus.py /ruta/huella.json`. Ejecutarlo con los servicios locales disponibles y el corpus estable.
- `scripts/evaluar_banco.py` se usa según el [manual](05_manual_evaluacion.md); `tests/test_evaluar_banco.py` comprueba el flujo aislado.
- La [matriz de la directora](../matriz_observaciones_directora.md) incluye el avance de cada una de sus siete observaciones. El ZIP de revisión incluye los archivos de esta etapa y el manifiesto SHA-256.

## Intervención del usuario

1. Aportar las diez consultas exactas de la directora y las 30 preguntas técnicas, con criterios y referencias en documentos separados.
2. Aportar el F-DC-124 aprobado del proyecto y completar la redacción literal de los objetivos y actividades. Actualizar el F-DC-125 al cierre.
3. Confirmar vigencia y aplicabilidad con la institución, decidir el alcance de los seis formatos faltantes y aportar sus originales si procede.
4. Cotejar y registrar la revisión humana de los 74 artículos, dando prioridad a los artículos 4, 16, 27 y 60. Completar la revisión de límites y registros en las filas de procedimientos con alertas.
5. Revisar y aprobar los instrumentos antes de cualquier sesión. Coordinar registro del software ante la DNDA por medio de la institución y carta de donación.
6. Aplicar la lista operativa de seguridad únicamente en la ventana autorizada y someter el paquete a revisión externa.
