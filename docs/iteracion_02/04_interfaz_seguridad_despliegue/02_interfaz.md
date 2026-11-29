# Interfaz pública y administración

- El aviso aparece junto al campo desde la pantalla inicial y se asocia al campo mediante `aria-describedby`.
- Una pregunta frecuente reemplaza el borrador y devuelve el foco al campo. Enter envía, Mayús+Enter introduce un salto. Una referencia síncrona bloquea el segundo envío durante la consulta. Los mensajes enviados se guardan en la conversación de forma independiente del borrador.
- La presentación usa nodos de React para negrita, cursiva, listas, títulos y código en línea. Las etiquetas y enlaces arbitrarios del contenido del modelo se muestran como texto. Los enlaces navegables a PDFs se derivan de la API.
- La interfaz distingue procesamiento, completa, parcial, insuficiencia, fuera de alcance, error técnico y servicio no disponible. La parcial muestra los pendientes incluso si el modelo los escribió en el cuerpo. Las respuestas conservan sus contradicciones y el orden de sus afirmaciones. Presentar el dato principal en la primera frase sigue siendo materia de evaluación generativa.
- El panel conserva expedientes técnicos, informes y acciones de revisión y activación. La vista distingue las cantidades de fragmentos activos y almacenados, permite partir identificadores largos y separa el estado de activación de la vigencia declarada.
