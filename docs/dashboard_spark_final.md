# SmartCityCE — Integración de Apache Spark en Streamlit

## Estado de la implementación

`dashboard/app.py` ya incorpora la pestaña **📈 Spark** y llama a `dashboard/spark_panel.py`. La pantalla consume **diez resúmenes CSV pequeños calculados con Spark y guardados en HDFS**; no intenta cargar 1,8 millones de filas en pandas y no ejecuta Spark al cambiar filtros.

El generador `Spark/scripts/generar_resultados.py` utiliza como fuente única el Parquet curado por los ETL existentes: `hdfs://localhost:9000/smartcityce/curated/energia_clima`. No vuelve a ejecutar los ETL, ni modifica los seis resultados Parquet existentes de la Issue #49 en `/smartcityce/analytics/{consumo_por_edificio,...}`.

## 1. Requisitos

- Hadoop HDFS encendido y accesible (`hdfs dfs -ls /smartcityce/curated/energia_clima`).
- Spark y Java disponibles; en el entorno del proyecto se usa `spark-submit` y Java 11.
- El proyecto se ejecuta desde la raíz del repositorio.
- Streamlit instalado con `bash scripts/install_dashboard.sh`.

## 2. Generar los resultados para el dashboard

```bash
bash scripts/preparar_spark_dashboard.sh
```

El script comprueba el Parquet y ejecuta Spark en `local[2]`. Si se generaron salidas anteriormente, **se detiene sin reemplazarlas**. Para regenerarlas conscientemente:

```bash
bash scripts/preparar_spark_dashboard.sh --overwrite
```

`--overwrite` solo reemplaza las diez carpetas de resultados del dashboard bajo `/smartcityce/analytics/spark/`. No borra datos originales, Parquet curados, resultados de la Issue #49, PostgreSQL ni MongoDB.

El cálculo usa `America/Costa_Rica` como zona horaria de sesión, coherente con los ETL y consultas Spark del proyecto.

## 3. Resultados y visualizaciones

| Carpeta HDFS (bajo `/smartcityce/analytics/spark/`) | Contenido y uso |
|---|---|
| `resumen` | Registros, edificios, sitios y fechas del dataset integrado |
| `conteo_sensores` | Ranking de edificios por número de mediciones |
| `mediciones_diarias` | Evolución y filtro por años |
| `temperatura_diaria` | Temperatura diaria de registros meteorológicos únicos por hora |
| `tendencia_mensual` | Valor eléctrico medio mensual y cantidad de lecturas |
| `actividad_sitio` | Registros por `site_id` |
| `categorias` | Registros por uso principal del edificio |
| `comparacion_anual` | Comparación de cantidad de lecturas por año |
| `correlacion_edificio` | Correlación de Pearson por edificio entre valor y temperatura |
| `anomalias_edificio` | Número de registros con `abs(z-score) > 3` por edificio |

Cada carpeta contiene un CSV de resultados agregados (`part-*.csv`) y `_SUCCESS`. La página tiene un límite de lectura de 2 MiB por tabla. Los valores originales de consumo (`value`) se conservan sin atribuirles automáticamente la unidad kWh.

El clima corresponde a la referencia histórica de Open-Meteo; se deduplican timestamps meteorológicos al calcular promedios diarios para evitar contar una observación por cada edificio. La correlación es descriptiva y no demuestra causalidad.

## 4. Pruebas

Validar sintaxis:

```bash
python3 -m py_compile dashboard/app.py dashboard/spark_panel.py Spark/scripts/generar_resultados.py tests/test_dashboard_spark.py
bash -n scripts/preparar_spark_dashboard.sh
```

Ejecutar las pruebas unitarias de las agregaciones (cinco pruebas con un dataset sintético pequeño):

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" spark-submit tests/test_dashboard_spark.py
```

Comprobar la salida real después del procesamiento:

```bash
hdfs dfs -ls /smartcityce/analytics/spark/
hdfs dfs -cat /smartcityce/analytics/spark/resumen/part-*.csv
```

## 5. Abrir la interfaz

```bash
bash scripts/start_all.sh
```

Abrir `http://localhost:8501`, seleccionar **📈 Spark** y pulsar **🔄 Actualizar datos**. Si faltan resultados, el dashboard lo informa sin inventar cifras. El comando de inicio **no ejecuta Spark**, por lo que los resultados deben generarse antes y volver a generarse solo cuando cambien los datos.

Para salir de Streamlit, usar `Ctrl+C` en la terminal. PostgreSQL, MongoDB y Hadoop permanecen encendidos.

## 6. Alcance y limitaciones

- El dashboard visualiza resultados existentes y no ejecuta consultas distribuidas interactivas.
- La prueba funcional completa requiere el HDFS real de cada integrante; las pruebas unitarias utilizan datos controlados.
- El valor eléctrico de BDG2 no se interpreta automáticamente como kWh.
- No hay atribución causal entre temperatura y consumo ni confirmación de fallos por las anomalías estadísticas.
- El acceso de PostgreSQL desde Windows/WSL2 y los contenedores MongoDB existentes depende de la configuración local de cada equipo; no forma parte del generador Spark.
