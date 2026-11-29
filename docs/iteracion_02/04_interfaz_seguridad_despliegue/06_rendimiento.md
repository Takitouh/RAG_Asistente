# Rendimiento provisional

La referencia a revisar con el usuario es mediana habitual inferior a 15 s y evitar superar 30 s en consultas ordinarias. Los timeouts y la saturación se tratan como incidencias técnicas. Estos valores quedan pendientes de validación como requerimientos no funcionales.

| Tramo | Consulta HTTPS de ensayo |
| --- | ---: |
| Embedding de consulta | 2.325 s |
| Recuperación semántica | 0.008 s |
| Recuperación léxica | 0.045 s |
| Selección | 0.406 s |
| Generación | 18.233 s |
| Validación | 0.00014 s |
| Total interno | 21.020 s |
| Cliente HTTP local con TLS | 21.066 s |

Los tramos de recuperación son subconjuntos del tiempo del motor. Los 0.046 s entre el cliente HTTP y la traza incluyen TLS local, presentación pública, transporte, servidor y cliente. Chrome reprodujo esa respuesta para medir presentación y comprobar interacción. La latencia adicional del proxy/túnel público quedó sin medir.

El registro previo de la Etapa 3 incluye errores y tiempos de las series A/H1/H2. En esta intervención también se verificaron un error de solicitud y los estados de saturación y timeout mediante pruebas deterministas. Una consulta HTTPS de 21 s queda por debajo de la referencia de 30 s. La muestra es insuficiente para estimar la mediana habitual. El tiempo predominó en generación y la carga del modelo y del embedding puede variar según la residencia de los modelos. La ejecución no modificó el motor ni sus presupuestos.
