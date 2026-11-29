# Ejecutor de bancos independientes

El ejecutor reutiliza el diagnóstico local y la configuración A. Admite dos ejecuciones separadas y conserva el orden e ID de los casos. El archivo de entrada usa únicamente `id` y `pregunta`. CSV con coma o JSON como arreglo de objetos. El archivo `rubrica_referencias.csv` se completa aparte con la respuesta esperada, criterio y referencias. Se une a los resultados por ID **después** de la ejecución, para evaluación humana.

Desde la raíz, cuando se autorice la validación y estén disponibles Ollama local, Qdrant local y los bancos aprobados:

```sh
PYTHONPATH=. uv run --offline --no-sync python -m scripts.evaluar_banco directora /ruta/directora.csv --salida /ruta/privada/resultado-directora
PYTHONPATH=. uv run --offline --no-sync python -m scripts.evaluar_banco definitiva /ruta/tecnica.json --salida /ruta/privada/resultado-definitiva
```

La primera orden requiere 10 casos y la segunda 30, con IDs únicos y preguntas válidas de hasta 1000 caracteres. Use una carpeta nueva por ejecución. Se lee SQLite en modo de solo lectura para clonar un snapshot temporal y Qdrant se consulta por el flujo de diagnóstico. Se mantienen los parámetros configurados de A y se exporta su configuración efectiva. El código de salida 0 indica ejecución sin error técnico de caso, el 1 indica al menos un caso con error técnico y el 2 señala entrada, configuración, almacenamiento o exportación inválidos.

JSON conserva los campos anidados. CSV serializa listas y objetos como JSON dentro de las celdas y neutraliza las fórmulas de celdas textuales. Se registran el modelo configurado o devuelto, versión principal, versiones autorizadas y citadas, candidatos, contexto preparado, fragmentos incluidos en la solicitud y confirmación de entrega cuando Ollama aporta evidencia. La respuesta original capturada pasa por el saneamiento del diagnóstico. Los campos sin generación quedan vacíos. La traza se referencia por ID en el resultado privado y el registro se conserva en la exportación de diagnóstico, fuera de la tabla de trazas históricas de la aplicación. Para errores anteriores a esa captura se documenta la excepción con su tipo y el campo de traza puede quedar vacío.

El equipo evaluador usará la rúbrica aprobada y el PDF autorizado para revisar pertinencia, fidelidad, cobertura, citas, separación de versiones, premisas, abstención, errores y tiempo. Registrar «No aplica» con justificación cuando corresponda. Conservar tiempos y errores en el análisis y acordar previamente los criterios de aprobación. Mantener consultas, salidas y rúbricas de los bancos institucionales en almacenamiento autorizado privado.
