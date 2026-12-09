# Principios de diseño de software

Cotejo de `a13b6db` y `fa3d073` en el límite de proveedores generativos.

| Principio | Evidencia concreta | Alcance |
| --- | --- | --- |
| Inversión de dependencias | `generation/providers.py::LLMProvider`, `generation/generator.py::NormativeGenerator.__init__`, `generation/rag_service.py::RAGService.__init__` | La generación normativa consume el contrato estructural. Ollama, Gemini y OpenRouter satisfacen el contrato. La composición predeterminada usa la fábrica y el servicio construye el recuperador concreto por defecto. |
| Responsabilidad única | `generation/external.py::ExternalProvider.complete`, `generation/generator.py::resolve_references`, `generation/citations.py` y `corpus/db.py` | El transporte, la validación de referencias, la construcción de citas y la persistencia tienen ubicaciones diferenciadas. `RAGService` conserva la coordinación de varias etapas como responsabilidad de aplicación. |
| Abierto a extensión, cerrado a modificación | `generation/providers.py::get_llm_provider` y adaptadores en `generation/external.py` | Cambiar entre adaptadores existentes requiere configuración. Incorporar otro transporte puede preservar la lógica consumidora y exige modificar la selección de la fábrica. |
| Sustitución de Liskov | Uso de `SimulatedLLMProvider` y adaptadores por el contrato `complete` | Hay sustitución operativa en el subconjunto de capacidades compartidas. El soporte de esquemas, verificación y perfiles de historial impone restricciones explícitas. La equivalencia de fidelidad o resultados queda fuera del contrato. |
| Segregación de interfaces | `LLMProvider` tiene una operación y dos propiedades. El recuperador y la gestión documental no se exponen en el contrato generativo. | Contrato pequeño ajustado a las necesidades de generación. El protocolo permite distintas representaciones de retorno que el consumidor normaliza. |

[Abstracción y restricciones](Justificacion_arquitectura_desacoplada.md).
