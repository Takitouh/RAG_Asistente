# Ejecución de diagnóstico del VPS

Ejecute estas comprobaciones desde una sesión autorizada en el VPS. El diagnóstico entregado se encuentra en `entrega_academica_final_fdc125/12_Despliegue_y_configuracion/diagnostico_vps.sh`. Use la copia del expediente en el VPS o transfiera únicamente ese script. El procedimiento consulta el estado de la instalación.

## Identificar el Compose efectivo

Desde la carpeta del despliegue, liste los proyectos y verifique el que atiende el dominio. El directorio debe contener el archivo de entorno referido por el proyecto si aplica.

```sh
docker compose ls
docker compose -f /ruta/al/compose-efectivo.yml -p PROYECTO_REAL ps
```

Los nombres de servicio esperados por el script son `app`, `qdrant` y `ollama`. Si el proyecto usa nombres distintos, obtenga primero la correspondencia y ejecute los controles manualmente sobre esos contenedores. Si el servicio web se ejecuta directamente con Uvicorn, verifique el SHA del checkout del servicio, el `/health` del puerto local y el entorno efectivo con el operador. El diagnóstico Compose requiere una aplicación en un contenedor del proyecto.

## Obtener y conciliar la evidencia

```sh
umask 077
script=/ruta/privada/diagnostico_vps.sh
compose=/ruta/al/compose-efectivo.yml
project=PROYECTO_REAL
bash -n "$script"
bash "$script" "$compose" "$project" | tee "$HOME/diagnostico-fdc125.txt"
```

Si hay varios archivos Compose, use el mismo conjunto y orden de la instalación. El script admite un único archivo. Para esos casos use los comandos del diagnóstico con el conjunto de opciones `-f` que corresponda, sin mostrar una configuración interpolada que pueda contener secretos.

1. **Imagen.** Registre `Referencia`, `ID`, estado y `Revisión OCI`. Si la revisión OCI falta, use el mapeo del registro de construcción o publicación. Distinga el ID de imagen del SHA de codebase.

   ```sh
   app_id=$(docker compose -f "$compose" -p "$project" ps -q app)
   image_id=$(docker inspect --format '{{.Image}}' "$app_id")
   docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$image_id"
   ```

2. **Proveedor y modelo.** Lea `LLM_PROVIDER`, `LLM_MODEL` y `EMBED_MODEL`. Si el proveedor es Ollama, confirme la etiqueta en `ollama list`. Para proveedores externos, conserve aparte el valor reportado por el servicio si ya existe evidencia técnica saneada. Los valores del script proceden de la configuración efectiva que lee el contenedor del diagnóstico. Si el proceso principal recibe parámetros adicionales del supervisor, contraste únicamente los campos permitidos.
3. **Corpus.** Compare los `version_id` declarados en el diagnóstico con las filas activas de `02_Inventario_documental.csv`. Registre fecha, familia, ID de versión y diferencia. Compruebe también el contador de la interfaz o la longitud de `active_corpus` del endpoint público. Si falta una familia, documente el estado técnico, revisión e identidad registrados para ella en el panel autorizado. Un contador aislado solo acredita el total observado.
4. **Acreditación.** Conserve el archivo bajo acceso de operador. Incorpore al informe únicamente fecha, SHA si está acreditado, referencia de imagen, modelo configurado, estado de salud y diferencias documentales saneadas.

Desde el equipo que posee el expediente y la salida del diagnóstico, obtenga la diferencia por ID:

```sh
python3 - /ruta/al/02_Inventario_documental.csv /ruta/al/diagnostico-fdc125.txt <<'PY'
import csv
import json
import re
import sys
from pathlib import Path

with open(sys.argv[1], encoding="utf-8-sig", newline="") as inventory:
    expected = {r["version_id"] for r in csv.DictReader(inventory)
                if r["activacion_evaluacion"] == "Activa"}
lines = Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()
tallies = [int(m[1]) for line in lines
           if (m := re.fullmatch(r"Versiones documentales autorizables=(\d+)", line))]
if len(tallies) != 1:
    sys.exit("El diagnóstico debe incluir un único total de versiones leído desde SQLite.")
observed = {r["version_id"] for line in lines if line.startswith('{"familia":')
            if (r := json.loads(line)).get("version_id")}
if tallies[0] != len(observed):
    sys.exit("El total del diagnóstico no coincide con sus identificadores.")
print("Candidato:", len(expected), "| VPS:", len(observed))
print("Solo candidato:", ", ".join(sorted(expected - observed)) or "ninguno")
print("Solo VPS:", ", ".join(sorted(observed - expected)) or "ninguno")
PY
```

La comparación de referencia es de 12 versiones y 384 fragmentos activos en el candidato frente a 11 activos observados anteriormente en la interfaz desplegada. El resultado actual depende de los IDs que entregue el VPS.
