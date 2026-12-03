# SmartCityCE · Integración final de Spark con Streamlit

## Qué añade

La pestaña Spark pasa a consumir **resultados calculados realmente por Spark** en HDFS, sin importar los 1,8 millones de registros a la memoria del dashboard.

Se preservan las pestañas existentes: Resumen, PostgreSQL (electricidad y temperatura), MongoDB y HDFS. El instalador modifica **solo el bloque `with spark_tab:`** de `dashboard/app.py` y crea una copia `dashboard/app.py.bak_spark`.

Los ETL de los compañeros (`Spark/jobs/*.py`) no se modifican. Se utiliza como fuente únicamente `hdfs://localhost:9000/smartcityce/curated/energia_clima`.

## Instalación

Descomprimir las carpetas `dashboard/`, `Spark/`, `scripts/` y `docs/` en la raíz del repositorio, **sin borrar otros archivos**.

```bash
bash scripts/integrar_dashboard_spark.sh
```

Revisar el `git diff` de `dashboard/app.py` si se desea comprobar el parche. La copia de seguridad se llama `dashboard/app.py.bak_spark` (no la subas a Git).

## Requisitos de ejecución

Debe existir el Parquet integrado en HDFS, Spark debe estar instalado y `spark-submit` disponible. El dashboard no ejecuta Spark automáticamente: los cálculos son deliberados, para evitar un procesamiento costoso cada vez que se abre el navegador.

Verifica el dataset:

```bash
hdfs dfs -ls /smartcityce/curated/energia_clima
```

Si falta, hay que ejecutar primero la preparación/integración Spark de tus compañeros en el orden adecuado, según `docs/Spark/`.

Primera ejecución de análisis:

```bash
bash scripts/preparar_spark_dashboard.sh
```

Si necesitas regenerar los resultados **existentes** tras cambiar los datos o el código:

```bash
bash scripts/preparar_spark_dashboard.sh --overwrite
```

`--overwrite` reemplaza exclusivamente las carpetas de salida bajo `/smartcityce/analytics/spark/` definidas en `generar_resultados.py`; no cambia `/smartcityce/curated` ni las bases de datos. **No borres el volumen Docker ni formatees HDFS.**

Iniciar la interfaz normalmente:

```bash
bash scripts/start_all.sh
```

Abrir `http://localhost:8501`, pestaña «Spark» y pulsar «Actualizar datos».

## Salidas en HDFS

| Carpeta bajo `/smartcityce/analytics/spark/` | Uso en interfaz |
|---|---|
| `resumen` | Total de mediciones, edificios, sitios y fechas |
| `conteo_sensores` | Ranking de edificios/medidores y conteos |
| `mediciones_diarias` | Evolución temporal y filtro por año |
| `temperatura_diaria` | Temperatura diaria sin multiplicar el clima por edificios |
| `tendencia_mensual` | Tendencia mensual del valor eléctrico |
| `actividad_sitio` | Distribución de registros por `site_id` |
| `categorias` | Agrupación por uso del edificio |
| `comparacion_anual` | Comparaciones entre años |
| `correlacion_edificio` | Correlación de Pearson temperatura/valor por edificio |
| `anomalias_edificio` | Conteos de valores con `|z-score| > 3` por edificio |

Las salidas son tablas CSV **agregadas** y pequeñas, destinadas exclusivamente a visualización. Cada salida es un directorio HDFS con archivo(s) `part-*.csv` y encabezado; el dashboard verifica el tamaño total antes de leerlas (máximo 2 MiB por tabla).

## Pruebas de aceptación

1. `python3 -m py_compile dashboard/app.py dashboard/spark_panel.py Spark/scripts/generar_resultados.py` sin errores.
2. `hdfs dfs -ls /smartcityce/analytics/spark/` muestra las 10 carpetas tras la ejecución exitosa.
3. En Streamlit las cinco pestañas originales siguen operativas.
4. Spark muestra métricas, ranking, serie diaria, temperatura, categorías, sitios, comparación anual, correlaciones y anomalías.
5. Cambiar los filtros visuales (año/ranking/mínimo de observaciones) actualiza los gráficos.
6. No hay datos ficticios; si una salida no existe se indica explícitamente.

## Alcance honesto de la rúbrica

- **Sí:** KPIs de energía/ambiente/IoT disponibles, cuatro tecnologías conectadas en la plataforma, análisis Spark y gráficos, filtros y tablas, mapa previo en PostgreSQL.
- **Pendiente fuera de esta interfaz:** verificar HDFS con al menos **dos DataNodes**; una fuente real de movilidad/eventos (no existe en el dataset actual); validación experimental y defensa.
- La columna `value` conserva su unidad de origen sin afirmar que sea kWh.
- El clima Open-Meteo representa una estación de referencia de Orlando, **no un sensor de temperatura instalado en cada edificio**.
- La unión de fuentes se hizo por timestamps. Los ETL advierten que no se validó la correspondencia exacta de instantes durante cambios de horario; una correlación calculada no demuestra causalidad.
- La pantalla **no ejecuta** `spark-submit` ni hace consultas Spark interactivas pesadas al filtrar: usa resultados previamente agregados y guardados en HDFS.

## Reversión

```bash
cp dashboard/app.py.bak_spark dashboard/app.py
```

## Notas

No se verificó esta versión contra las bases y el HDFS de tu computadora. Se comprobó sintaxis Python y shell; el cierre funcional requiere ejecutar los análisis en Ubuntu y comprobar la página Spark.
