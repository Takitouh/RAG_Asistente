# Preservación de evidencias de validación

El historial de código conserva el banco aprobado, su rúbrica, el ejecutor y sus pruebas, el informe de validación, el resumen agregado y las mediciones de integridad. Las ramas experimentales y la documentación previa mantienen su historial.

| Evidencia | Custodia |
| --- | --- |
| Primeros intentos, JSON y CSV originales por proveedor | `data/validacion_definitiva/`. Almacenamiento local privado. |
| Copia de revisión, resultados individuales, matriz pareada y campos humanos vacíos | `revision_validacion_tecnica_definitiva.zip` y sus copias locales en `resultados_validacion_definitiva/`. El ZIP conserva su manifiesto original. |
| Huellas del ejecutor, del corpus y de los insumos congelados | `banco_definitivo/SHA256SUMS` y `resultados_validacion_definitiva/integridad/`. |
| Evidencias de intervenciones experimentales | Ramas, informes y exportaciones anteriores. El manifiesto de inventario histórico está en `data/diagnosticos/consolidacion_1_0/evidencias_historicas.sha256`. |
| Distribución candidata anterior | `normativa-tg-1.0.0-candidato.zip` y su manifiesto previo. |

El [manifiesto de preservación](EVIDENCIAS_SHA256SUMS) fija las huellas de las copias custodiadas. En un espacio que contenga todos esos archivos, comprobar el manifiesto desde la raíz del repositorio:

```sh
sha256sum -c docs/iteracion_02/05_validacion_documentacion/EVIDENCIAS_SHA256SUMS
```

El paquete académico se conserva separado de la distribución instalable. Los campos de revisión humana siguen vacíos. Las calificaciones preliminares por IA y los resultados individuales mantienen sus valores originales.
