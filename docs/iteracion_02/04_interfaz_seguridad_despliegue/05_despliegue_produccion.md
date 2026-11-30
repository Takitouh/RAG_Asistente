# Producción local y publicación posterior

Se probó el build de Vite servido por FastAPI con HTTPS local, una instancia Uvicorn de un solo proceso, una copia SQLite y los servicios Ollama y Qdrant del equipo. Los Compose pasaron validación sintáctica. La ejecución de una nueva imagen Docker y la publicación por el túnel quedan para una ventana autorizada.

## Inicio en el equipo

Desde la raíz, con Python 3.12, las dependencias ya instaladas, Ollama y Qdrant operativos y el corpus autorizado:

```sh
cd frontend
npm run build
cd ..
umask 077
mkdir -p "$HOME/.config/normativa-tg"
chmod 700 "$HOME/.config/normativa-tg"
```

Para generar o rotar, crear un archivo con permisos restrictivos y escribir directamente una clave aleatoria. La segunda orden reemplaza una clave anterior de ese archivo. Coordinar la rotación si ya existe un servicio en operación.

```sh
install -m 600 /dev/null "$HOME/.config/normativa-tg/admin.key"
.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(48))' > "$HOME/.config/normativa-tg/admin.key"
```

Guardar la clave en el gestor local autorizado del responsable. Mantenerla fuera de Git, correo y chat. Para iniciar o reiniciar el perfil seleccionado, configurar `GOOGLE_API_KEY` en el entorno privado de FastAPI y sustituir el origen de ejemplo por el origen HTTPS real:

```sh
export ADMIN_API_KEY="$(cat "$HOME/.config/normativa-tg/admin.key")"
export APP_ENV=production
export PUBLIC_ORIGIN=https://normativa.example.org
export LLM_PROVIDER=gemini
export LLM_MODEL=gemini-3.1-flash-lite
uv run --offline --no-sync uvicorn normativa.api.main:app \
  --host 127.0.0.1 --port 8000 --workers 1 \
  --limit-concurrency 32 --no-proxy-headers --no-server-header
```

Uvicorn en loopback puede recibir HTTP del proxy local. El navegador se conecta por HTTPS al origen configurado. Detener con Ctrl+C en esa terminal o mediante el gestor del proceso exacto. Tras detener, retirar el valor exportado con `unset ADMIN_API_KEY`. Si se rotó la clave, iniciar de nuevo y comprobar cierre de sesiones anteriores.

Para un ensayo, apuntar `SQLITE_PATH` a una copia, utilizar un puerto libre y sustituir `PUBLIC_ORIGIN` por la URL HTTPS de ensayo. Uvicorn admite `--ssl-keyfile` y `--ssl-certfile` para un TLS local propio. Para probar en Chrome, usar un certificado confiable para el nombre de ensayo. Ejecutar las órdenes desde la raíz conserva la resolución de las rutas PDF relativas.

## Verificación y publicación manual

1. Comprobar `/health`, la página inicial, recargas de `/admin` y `/admin/login` y un JS/CSS referenciado por el HTML. Comprobar 404 para recursos de desarrollo y privados, como `/src/main.tsx`, `/.env`, `/data/db/normativa.db` y un mapa de código. Verificar 401 en `/api/admin/stats` con sesión ausente.
2. Ingresar por HTTPS, comprobar el panel, cerrar sesión y confirmar 401 de nuevo. Enviar una pregunta de prueba y cotejar una cita y su página física con el PDF servido.
3. Identificar en el servidor la regla vigente de Apache o del túnel para el dominio. Alinear `PUBLIC_ORIGIN` con su origen HTTPS exacto. En una ventana acordada, dirigir el upstream del sitio a `http://127.0.0.1:8000`. Conservar la regla anterior para revertir en caso de fallo. El HTTPS público termina en el proxy o túnel gestionado.
4. Comprobar que solo el frontend/API tengan ruta pública y que los puertos internos no se publiquen. Contrastar desde el host `ss -lnt` y las reglas del firewall. Para Qdrant que ya se ejecuta, verificar el volumen actual y el proyecto de Compose. Aplicar en ventana autorizada la configuración loopback con `docker compose up -d --no-deps qdrant`; Docker puede recrear el contenedor asociado. Evitar `down -v`. Ejecutar los validadores y repetir las comprobaciones HTTP desde el origen administrado.
5. Autorizar la publicación por separado tras revisar interfaz, seguridad, estado del corpus y limitaciones de calidad. La configuración predeterminada de la entrega académica es local.

El perfil opcional `docker-compose.prod.yml` usa contenedores internos para Ollama y Qdrant y datos gestionados en volúmenes. Preparar una copia de los volúmenes con el corpus, las rutas y modelos antes de levantarlo. Validar con `docker compose -p normativa-ensayo -f docker-compose.prod.yml config -q`, evitando imprimir variables interpoladas. Si dispone de imagen preparada y volúmenes respaldados, ejecutar `docker compose -p normativa-ensayo -f docker-compose.prod.yml up -d --no-build`. Detener esa instancia con el mismo proyecto y archivo, seguido de `stop`. Mantener el perfil local por Uvicorn cuando los servicios internos existentes ya sostienen el corpus.


## Selección explícita del proveedor

La alternativa local y predeterminada del repositorio usa `LLM_PROVIDER=ollama` y `LLM_MODEL=qwen2.5:7b`. Para el despliegue seleccionado, definir `LLM_PROVIDER=gemini` y `LLM_MODEL=gemini-3.1-flash-lite` en el entorno de FastAPI o del servicio `app` de Compose. Guardar `GOOGLE_API_KEY` únicamente en su entorno privado. OpenRouter usa `LLM_PROVIDER=openrouter`, un ID de modelo explícito y `OPENROUTER_API_KEY`. Los tres modos requieren Ollama con BGE-M3 para la recuperación. [Guía de proveedores](../03_motor_rag/23_proveedores_generativos.md)
