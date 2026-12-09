# Despliegue y configuración demostrativa

El F-DC-125 registra AWS EC2, Docker Compose y el acceso mediante HTTPS por Cloudflare en el dominio `colombiandev.software`. La configuración versionada `docker-compose.prod.yml` define App, Qdrant y Ollama, con volúmenes para SQLite y PDF, vectores y modelos. Expone solo la aplicación en loopback. El proxy o túnel opera fuera del archivo. El repositorio también documenta la configuración con Uvicorn gestionado en el host. PENDIENTE: Verificar la topología y proyecto efectivos en el VPS, la referencia de imagen y la configuración del proxy.

En el host, use el archivo Compose y proyecto que realmente atienden el upstream:

```sh
bash entrega_academica_final_fdc125/12_Despliegue_y_configuracion/diagnostico_vps.sh docker-compose.prod.yml
``

El diagnóstico registra estado de servicios, imagen e ID, revisión OCI si existe, montajes, salud, configuración efectiva del proceso diagnóstico para el proveedor y modelo seleccionados, modelos locales y versiones activas aptas para consulta. Si el servicio se inicia con una configuración adicional aplicada solo al proceso principal, coteje manualmente los campos permitidos en esa fuente. Para servicios externos, coteje el modelo reportado a partir de una traza técnica autorizada y saneada, si existe. La selección configurada y el modelo reportado son verificaciones distintas. En instalaciones con Uvicorn directo, identifique la unidad o proceso correcto desde el gestor del servicio, revise el SHA de su checkout con `git rev-parse HEAD` y compruebe `/health` desde loopback. Contraste la configuración seleccionada de su archivo privado sin publicar la salida completa.

Compare los IDs listados con la [inventario público de referencia](../../docs/iteracion_02/05_validacion_documentacion/01_inventario_documental.csv). Los estados de publicación, facturación y respaldo se acreditan con los soportes del servidor. PENDIENTE: Conciliación de los 11 documentos activos, imagen y modelo efectivos, montajes, reglas HTTPS y evidencia de respaldo y restauración.

**Fuentes** · `docker-compose.yml`, `docker-compose.prod.yml`, `Dockerfile`, `docs/iteracion_02/04_interfaz_seguridad_despliegue/05_despliegue_produccion.md` y `docs/iteracion_02/procedimiento_publicacion_v1.1.0.md`. [Manual técnico](../09_Manual_tecnico.md).
