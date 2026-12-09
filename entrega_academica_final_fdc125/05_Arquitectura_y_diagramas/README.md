# Figuras de arquitectura

Referencia técnica `a13b6db`, cotejada con `fa3d073`. Cada figura dispone de fuente Mermaid y SVG vectorial en esta carpeta. Los SVG de diagramas de flujo y del modelo relacional se renderizaron con Graphviz a partir de las mismas relaciones. La secuencia muestra el recorrido de una respuesta con citas.

| Nº | Figura | Fuente editable | Figura vectorial | Fuente de implementación |
| --- | --- | --- | --- | --- |
| 1 | Arquitectura general | [Mermaid](01_arquitectura_general.mmd) | [SVG](01_arquitectura_general.svg) | `src/normativa/api/main.py`, `frontend/src/` |
| 2 | Despliegue y alternativa local | [Mermaid](02_despliegue.mmd) | [SVG](02_despliegue.svg) | `Dockerfile`, `docker-compose.yml`, `docker-compose.prod.yml`, procedimiento de VPS |
| 3 | Componentes de software | [Mermaid](03_componentes.mmd) | [SVG](03_componentes.svg) | `src/normativa/{api,corpus,generation,retrieval}/` |
| 4 | Modelo SQLite | [Mermaid](04_modelo_sqlite.mmd) | [SVG](04_modelo_sqlite.svg) | `corpus/db.py::init_db`; campos seleccionados y referencia de traza sin FK |
| 5 | Familias y versiones | [Mermaid](05_familias_y_versionamiento.mmd) | [SVG](05_familias_y_versionamiento.svg) | `corpus/db.py`; índice de actividad por familia y reglas de autorización |
| 6 | Ingesta | [Mermaid](06_ingesta.mmd) | [SVG](06_ingesta.svg) | `api/admin.py`, `corpus/service.py` y perfiles |
| 7 | Flujo RAG | [Mermaid](07_flujo_rag.mmd) | [SVG](07_flujo_rag.svg) | `generation/rag_service.py`, `generation/generator.py`, `generation/citations.py` |
| 8 | Contextualización | [Mermaid](08_contextualizacion.mmd) | [SVG](08_contextualizacion.svg) | `generation/conversation.py`, `config.py`, `frontend/src/hooks/useChat.ts` |
| 9 | Secuencia de consulta | [Mermaid](09_secuencia_consulta.mmd) | [SVG](09_secuencia_consulta.svg) | `api/query.py`, `generation/rag_service.py` |
| 10 | Administración y activación | [Mermaid](10_administracion.mmd) | [SVG](10_administracion.svg) | `api/admin.py`, `corpus/service.py` |
| 11 | Proveedores y DIP | [Mermaid](11_proveedores_dip.mmd) | [SVG](11_proveedores_dip.svg) | `generation/{providers,external,generator,rag_service}.py` |
