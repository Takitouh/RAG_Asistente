# Notas de versión 1.0.0

El candidato evaluado fue `f6b48e2fc0b3ae90c024117a3d8ec0778f96bf6d`. El cierre incorpora el instrumento, las pruebas del ejecutor y la documentación, con el mismo código productivo del candidato. El tag anotado y la publicación se reservan para después de la revisión sustantiva y la aprobación de la entrega.

## Configuración seleccionada

| Uso | Proveedor | Modelo | Alcance de verificación |
| --- | --- | --- | --- |
| Despliegue seleccionado | `gemini` | `gemini-3.1-flash-lite` | 30 intentos reales en el banco definitivo. Requiere `GOOGLE_API_KEY` privada en FastAPI. |
| Alternativa local y valor predeterminado | `ollama` | `qwen2.5:7b` | 30 intentos reales en el mismo banco. |
| Proveedor adicional | `openrouter` | ID explícito según el modelo elegido | Pruebas simuladas. Requiere `OPENROUTER_API_KEY` privada en FastAPI. |

Todos los perfiles usan Ollama con BGE-M3 para embeddings y el mismo corpus en Qdrant y SQLite. El perfil externo envía la pregunta y los pasajes seleccionados del corpus autorizado. Para preparar una instancia, instalar el backend y compilar React, disponer de las copias autorizadas del corpus, verificar el montaje de Qdrant y configurar el entorno privado de FastAPI. [Instalación y comandos](../../README.md) · [Manual técnico](07_manual_tecnico.md)

## Evidencia y limitaciones

La revisión preliminar por IA calificó 15/30 respuestas de Gemini y 7/30 de Ollama como correctas. Gemini presentó un HTTP 503 remoto y Ollama cuatro rechazos del contrato. Las dos configuraciones coincidieron en candidatos en los 30 pares y en contexto entregado en 10. La selección de Gemini usa un conteo conservador por bytes, por lo que esta comparación incluye diferencias de contexto. Pasar el contrato acredita la estructura de la salida. La verificación sustantiva requiere comprobar fidelidad, cobertura y respaldo de las citas.

Se preservan los resultados individuales, la comparación pareada y la exportación con campos humanos vacíos en el archivo privado de revisión. El informe histórico documenta también el fallo generativo preexistente ante una premisa falsa. La aplicación es orientativa. Puede omitir condiciones y generar atribuciones incorrectas de versión aun con filtros correctos en la recuperación. [Validación definitiva](../iteracion_02/05_validacion_documentacion/11_validacion_tecnica_definitiva.md) · [Evidencia histórica y fallo de premisa falsa](../iteracion_02/03_motor_rag/24_consolidacion_1_0.md)

## Entrega y publicación posterior

El paquete de distribución reúne código de aplicación, ejemplo de configuración, dependencias fijadas, herramientas de verificación y documentación. Su manifiesto identifica el commit empaquetado y las huellas de sus archivos. Para instalar una instancia con el corpus de la evaluación, usar los datos autorizados suministrados por el equipo custodio.

Tras completar la revisión sustantiva y aprobar la entrega, comprobar que `main` apunta al SHA final informado y que el motor coincide con el candidato. Usar el SHA final aprobado en el comando de tag.

```sh
git switch main
git status --short
sha_final=$(git rev-parse HEAD)
printf "%s\n" "$sha_final"
git diff --exit-code f6b48e2 HEAD -- src frontend Dockerfile docker-compose.yml docker-compose.prod.yml pyproject.toml uv.lock .env.example .dockerignore
git tag -a v1.0.0 "$sha_final" -m "NORMATIVA-TG UTS 1.0.0"
git show --no-patch v1.0.0
git push --atomic origin main refs/tags/v1.0.0
```

Adjuntar el ZIP de distribución y su SHA-256 a la entrega aprobada. Conservar el ZIP académico de revisión por el canal de custodia correspondiente.
