# Accesibilidad básica y responsive

Elementos revisados con Chrome local y pruebas de interacción de Vitest:

- Aviso visible y asociado al campo. Campo, envío y menú móvil con nombres accesibles.
- Estado de procesamiento anunciado con `role=status`; conversación con `role=log`; error técnico con `role=alert`.
- Una consulta sugerida devuelve el foco al campo. Enter envía y se conserva Mayús+Enter para insertar saltos. La composición del teclado se respeta.
- Resumen nativo desplegable, enfoque visible y vínculo con destino de PDF explícito. El bloque conserva líneas y texto íntegro.
- La tabla de administración conserva desplazamiento horizontal propio en anchos estrechos. Los valores largos admiten salto de línea. Se verificó el ancho global del panel.
- Consultar `evidencias/chrome.txt` y `evidencias/capturas/` para los anchos y resultados observados. Las capturas móviles corresponden a viewports emulados de Chrome de escritorio. Quedan pendientes dispositivos físicos, visores nativos de PDF y evaluación con lectores de pantalla y participantes.
