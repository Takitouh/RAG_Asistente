# Inventario documental consolidado

La [matriz CSV](01_inventario_documental.csv) contiene las 13 versiones registradas. Para cada una coinciden la huella del PDF de referencia, la del archivo almacenado y la registrada en SQLite. Hay dos acuerdos, dos procedimientos y nueve formatos. Los Word originales de los formatos permanecen separados de sus PDF derivados. Las fechas se consignan con la precisión de la evidencia disponible, de día en los acuerdos y de mes y año cuando así figura en el pie de aprobación. En P-DC-28 y P-DC-29 se conserva «abril de 2024» como precisión directamente legible. La fecha exacta que figuraba en Etapa 2 requiere fuente adicional si se necesita citar el día.

| Identidad | Páginas físicas | Estado técnico | Lectura documental |
| --- | ---: | --- | --- |
| Acuerdo 01-026 del 27 de julio de 2021 | 27 | Procesado, aprobado técnicamente y activo | Identidad corroborada. Confirmar aplicabilidad y vigencia actual. |
| Acuerdo 01-021 del 18 de julio de 2019 | 19 | Procesado, aprobado técnicamente e inactivo | Original histórico. Los artículos 3 y 72 del Reglamento 2021 documentan la derogatoria de disposiciones anteriores. Confirmar un eventual uso histórico o de transición con la institución. |
| Copia histórica rotulada como 2021 en Iteración 1 | 19 | Evidencia archivada de la discrepancia de identidad | Su SHA-256 coincide byte por byte con el Acuerdo 01-021 de 2019. Esta evidencia figura en Etapa 2 fuera del inventario de las 13 versiones actuales. |

La prueba de duplicado conserva las huellas en [duplicado histórico](evidencias/duplicado_historico.txt). La revisión técnica de SQLite acredita el estado del proceso documental. La activación habilita la consulta en el prototipo. La vigencia y aplicabilidad institucional se verifican mediante confirmación independiente, incluida la posible aplicación transitoria. Ver [confirmaciones pendientes](04_confirmaciones_vigencia.md).
