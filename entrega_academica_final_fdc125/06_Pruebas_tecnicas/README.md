# Anexo F. Validación técnica pública

| Evidencia | Resultado y alcance |
| --- | --- |
| Pruebas archivadas del candidato `a13b6db` | 498 Pytest aprobadas, 7 omitidas y 2 xfail. 52 pruebas Vitest aprobadas, con TypeScript y build correctos. Los resultados de regresión acreditan los casos cubiertos por las suites. |
| Banco formal del candidato `a13b6db` con Gemini | 14 cumple, 10 parcial y 6 no cumple en 30 consultas. Mediana 2,70 s. Los casos A19 y R11 contienen errores de interpretación y requieren revisión humana. |
| Prueba funcional acotada de Ollama en `a13b6db` | Una consulta con Qwen2.5:7b y BGE-M3. Respuesta completa con cita del art. 2, p. 3 de 2021 y latencia de 12,76 s. |
| Nueva comprobación de la rama pública | 52 pruebas Vitest aprobadas en ocho archivos. TypeScript y Vite compilaron 1.610 módulos. |
| Visualización | Pruebas del frontend y capturas locales documentadas por entorno. El salto a página depende del visor. |

**Hallazgos abiertos.** A19 trasladó al régimen posterior un plazo que la disposición citada asigna a otro supuesto. R11 generalizó el derecho a prórroga y omitió la exclusión del régimen posterior. Los dos casos bloquean la aprobación normativa del candidato según el cierre formal. El dictamen humano y la validación con participantes corresponden al expediente institucional.

[Totales por categoría](../07_Banco_y_revision_humana/Totales_por_categoria.csv) · [Resumen de resultados técnicos](../07_Banco_y_revision_humana/Resumen_resultados.json) · [Prueba local](../../docs/cierre_academico_fdc125/02_Prueba_funcional_Ollama.md) · [Matriz de recomendaciones](../08_Matriz_recomendaciones_directora.md).
