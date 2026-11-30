# Consolidación del candidato 1.0.0

La incorporación de `c8ea352` a `main` se hizo por avance rápido desde `9301735`. Los commits de integración y cierre diagnóstico siguen en el historial. El siguiente commit de consolidación contiene cambios de distribución, dependencias y documentación. El flujo RAG de aplicación, los ejecutores y los tests son idénticos a los del commit aprobado.

## Inventario de producción y archivo académico

| Componente | Decisión para 1.0.0 | Evidencia conservada |
|---|---|---|
| Contrato `legacy`, expansión S1, BGE-M3 con embeddings originales, SQLite y Qdrant | Ruta estable. Ollama `qwen2.5:7b` es el valor predeterminado. Gemini y OpenRouter se seleccionan en el backend. | [Arquitectura y flujo](02_flujo_rag_proveedor.md) y [guía de proveedores](23_proveedores_generativos.md). |
| Contratos `compact`, `corrected` y `natural_cited` | Desactivados en el perfil estable. Se conservan en `main` porque sus rutas comparten el generador y el diagnóstico. Retirarlos exigiría separar código y pruebas de reproducción. | Informes 10, 11 y 13 de esta carpeta. |
| Verificador de segunda inferencia | Desactivado por defecto. Se conserva su módulo y sus pruebas. Los proveedores externos requieren legacy sin verificador. | [Informe de verificación](11_abstenciones_verificacion_fidelidad.md). |
| Embeddings contextuales y colección `normativa_exp_contextual` | Modo experimental desactivado. Se retiran del ejemplo de entorno los parámetros específicos de enriquecimiento y de colección experimental. Se conserva la colección y su validador. | [Informe de embeddings](10_informe_contrato_embeddings.md). |
| Opciones de verificación experimental | Se conservan los valores internos y se retiran del ejemplo los ajustes particulares de timeout y salida del verificador. | Configuración histórica en Git. |
| `pytest`, `psutil`, `llama-index-llms-ollama` | Disponibles en el grupo `dev`. Pytest se usa en regresiones y las otras dos dependencias en `scripts/check_env.py`. El runtime aún instala Pytest como dependencia transitiva de `llama-index-embeddings-ollama` a través de `pytest-asyncio`. Se conserva el paquete de embeddings ya validado. | Lockfile y comando `uv sync --locked`. |
| `llama-index-vector-stores-qdrant` | Retirada de la distribución y del lockfile. La aplicación y sus ejecutores usan `qdrant-client` directamente. | Dependencia anterior preservada en `c8ea352`. |
| Ejecutores de matrices y bancos | Permanecen en el repositorio con sus fixtures e informes. La imagen de aplicación solo recibe código y archivos del build. El ZIP de distribución elige explícitamente los archivos operativos. | Este inventario, las ramas y las exportaciones locales. |

### Ramas de archivo

| Rama | Último commit | Ensayo |
|---|---|---|
| `experiment/reranking-small-to-big` | `4143e9c` | Cross-Encoder, reranking y Small-to-Big |
| `experiment/structural-expansion-mmr` | `c3002d8` | Expansión y MMR. S1 se incorporó previamente a la ruta estable |
| `experiment/extractive-context` | `d15b3cd` | Diagnóstico 503 y compresión extractiva |
| `experiment/hybrid-retrieval-coverage` | `0591e8c` | BM25, RRF, cobertura y control vectorial |
| `experiment/aspect-based-generation` | `bcd00b6` | Generación y citación por aspectos |
| `experiment/evidence-reader` | `e7fff8e` | Lectores de evidencia y presentación desacoplada |

Las ramas actúan como archivo de código, pruebas e informes. Los documentos versionados y exportaciones privadas conservan su ubicación. El manifiesto SHA-256 en `data/diagnosticos/consolidacion_1_0/evidencias_historicas.sha256` permite verificar las exportaciones locales disponibles sin duplicarlas en la distribución.

## Distribución e instalación

El ZIP se genera a partir del commit candidato mediante selección explícita de archivos versionados. Contiene código de aplicación, configuración de muestra, instrucciones y herramientas de operación. Excluye los PDF del corpus, las bases, las trazas, los respaldos, los resultados crudos, los entornos locales, la caché y las credenciales. El contenido del ZIP se compila siguiendo el [README](../../../README.md). Los datos autorizados se preparan por separado según el [manual técnico](../../entrega_final/07_manual_tecnico.md) y la [guía de producción](../04_interfaz_seguridad_despliegue/05_despliegue_produccion.md).

Para reproducir la selección del archivo histórico desde la raíz del repositorio:

```sh
git archive --format=zip --prefix=normativa-tg-1.0.0/ --output=normativa-tg-1.0.0-candidato-reconstruido.zip f6b48e2 \
  README.md .env.example .dockerignore Dockerfile docker-compose.yml docker-compose.prod.yml pyproject.toml uv.lock \
  src frontend docs/entrega_final/07_manual_tecnico.md \
  docs/iteracion_02/03_motor_rag/02_flujo_rag_proveedor.md \
  docs/iteracion_02/03_motor_rag/23_proveedores_generativos.md \
  docs/iteracion_02/03_motor_rag/24_consolidacion_1_0.md \
  docs/iteracion_02/04_interfaz_seguridad_despliegue/05_despliegue_produccion.md \
  scripts/diagnosticar_rag.py scripts/diagnosticar_generacion_privada.py scripts/evaluar_banco.py \
  scripts/indexar_contextual.py scripts/validate_qdrant_chunks.py scripts/migrar_perfiles_documentales.py \
  scripts/medir_integridad_corpus.py ':(exclude)frontend/src/tests'
```

## Limitaciones conocidas

- La incorporación de proveedores amplía la configuración de generación. Las citas verifican el origen documental y deben cotejarse con lo que afirma la respuesta. C4 y C8 mostraron recuperación incompleta de fuentes. Las premisas falsas, excepciones y abstenciones siguen siendo casos frágiles.
- La evaluación sintética automática de A con S1 obtuvo 8/13 en la rúbrica histórica y 7/13 en el cotejo integral por IA, con 0/2 abstenciones correctas. En pruebas anteriores, el caso Ollama de premisa falsa conservó el contenido correctivo pero declaró un estado parcial incoherente. Resultados del lector archivados en `e7fff8e`. [Registro del fallo](21_correccion_metadatos_documentales.md#pruebas-y-reproducción).
- Gemini se probó con inferencias autorizadas. En la última reproducción C6 devolvió una parcial válida y C10 recibió HTTP 503 remoto. El límite conservador por bytes recortó contexto en nueve casos históricos. OpenRouter se verificó con respuestas simuladas y sigue pendiente una comprobación autenticada. [Diagnóstico y alcance de las pruebas](23_proveedores_generativos.md#cierre-de-la-integración).
- El banco histórico de 30 preguntas de `docs/entrega_final` corresponde a una etapa anterior y usa mayoritariamente el Reglamento de 2019. La validación definitiva del candidato queda para revisión externa.

## Verificación del candidato

| Comprobación | Resultado |
|---|---|
| Pytest completo con `RUN_OLLAMA_INTEGRATION=1`, Ollama local y SQLite temporal | **297 aprobadas, 1 fallida, 0 omitidas**. El único fallo fue el caso conocido `test_calidad_generativa_real_ollama[premisa]`. La respuesta mantuvo el dato, la voluntariedad y las citas esperadas. Declaró `partial` y añadió como pendiente el grupo Ámbar. Se conservó la aserción original. |
| Vitest y build de frontend | **31 aprobadas** en cinco archivos. TypeScript y Vite completaron el build. |
| Lockfile e instalación sin grupo dev en Python 3.12 | Versión Python del paquete **1.0.0**, importación FastAPI y presencia de `/api/query` verificadas. Las versiones de las dependencias restantes coinciden con el lockfile anterior. |
| Docker y Compose | Ambos archivos Compose pasaron `config -q`. Se compiló `normativa-tg:1.0.0-candidato` y se verificaron backend y frontend en un contenedor sin red ni volúmenes. El contenedor de prueba carecía de `.env` y de bases montadas. |
| Validadores original y contextual | **565 puntos por colección**, cero discrepancias o pendientes. |
| Integridad antes y después | Huellas coincidentes de SQLite y de ID, payload y vector de ambas colecciones. SQLite reportó `ok` y claves foráneas válidas. Se conservaron **565 chunks, 384 activos, 13 versiones, 12 activas, 74 artículos de 2021 y 293 trazas**. |
| Comparación de código contra `c8ea352` | Sin diferencias en `src/`, `frontend/`, `scripts/`, `tests/` ni en los archivos Compose. |

La validación del banco definitivo se ejecutó después de esta consolidación y se describe en el [informe de validación](../05_validacion_documentacion/11_validacion_tecnica_definitiva.md). Los registros detallados de las verificaciones se conservan en `data/diagnosticos/consolidacion_1_0/`.
