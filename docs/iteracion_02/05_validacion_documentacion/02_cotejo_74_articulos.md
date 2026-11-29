# Cotejo del Reglamento 2021

La [matriz de 74 artículos](02_cotejo_74_articulos.csv) parte de la matriz de Etapa 2 y extrae de nuevo el PDF mediante Poppler, con un lector distinto del empleado durante la ingestión. Detecta capítulos, encabezados, parágrafos y literales a partir de sus marcas impresas. El cuerpo se compara en orden con los fragmentos de SQLite, descontando encabezados añadidos al indexar, marcadores estructurales comparados aparte, pie institucional y margen vertical. La comparación preserva acentos y números, e ignora caja, espacios y puntuación. Las puntuaciones y diferencias son indicios para cotejo con el original.

El extractor encontró los artículos 1 a 74 y **18 artículos con continuidad entre páginas**. Sus rangos físicos coinciden con la cobertura agregada de SQLite y con la Etapa 2. En las páginas del articulado el número físico coincide con el pie impreso. Resultado automatizado: **70 filas con concordancia textual y cuatro con alertas**. Los parágrafos titulados sin número se localizaron en los fragmentos `par_único`; la columna correspondiente permite ver que el metadato numérico es nulo.

| Artículo y página física | Hallazgo | Impacto y revisión solicitada |
| --- | --- | --- |
| 4, pág. 4 | El segundo literal «a» sigue a «f». Existe un ID distinto para cada «a». El cotejo marca que SQLite pasa de «tiene la posibilidad» a «generar», con pérdida de la preposición «de» que antecede a la lista en el PDF. | Citar el literal por su posición y contenido. Cotejar la frase del cuerpo y registrar la discrepancia antes de proponer un cambio. |
| 16, pág. 8 | Las letras a) y b) están en el cuerpo del parágrafo 2; el metadato individual de inciso queda vacío. | El texto se conserva. La cita puede identificar el parágrafo sin señalar la condición por letra. Verificar junto a «únicamente», la excepción de Seminario y la del pago. |
| 27, págs. 12–13 | Hay dos series subordinadas, a–d en el parágrafo 2 y a–f en el 3. Se conservan en el cuerpo. En el parágrafo 3, el PDF muestra «a seguir es:» y el fragmento pasa de «a seguir» a la lista. | La palabra omitida y la rotulación deben cotejarse. Las series pertenecen a contextos distintos y su repetición conserva el sentido de la fuente. |
| 60, pág. 24 | La fuente muestra «de grado» y SQLite almacena «degrado». | El corte de palabra puede afectar recuperación léxica. Confirmar el contexto de abandono sin justa causa y «no aprobado». |

Se inspeccionaron visualmente las páginas 4, 8, 12, 13 y 24 como muestras dirigidas. La revisión humana formal de los 74 artículos queda pendiente. El responsable debe revisar cada fila junto al PDF y registrar fecha, resultado y responsable en el medio institucional autorizado. Una marca técnica no reemplaza la revisión normativa.
