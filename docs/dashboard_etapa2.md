# SmartCityCE — Dashboard, etapa 2

## Objetivo

Ampliar la interfaz Streamlit existente con:

- Una pestaña **Hadoop HDFS** que muestra tamaños, presencia de los seis archivos y una vista previa acotada de CSV procesados.
- Una pestaña **Spark** que lee exclusivamente resultados de agregación **generados por Spark** y guardados en HDFS.

Se mantienen las pestañas PostgreSQL y MongoDB de la etapa 1. La interfaz no escribe en las bases ni en HDFS.

## Archivos

| Ruta | Acción |
|---|---|
| `dashboard/app.py` | Reemplazar el archivo de la etapa 1. |
| `dashboard/hdfs_data.py` | Nuevo archivo de consulta HDFS. |
| `dashboard/database.py`, `dashboard/queries.py`, `dashboard/requirements.txt` | Se incluyen sin cambios respecto a la etapa 1. |
| `Spark/scripts/generar_resultados.py` | Nuevo script para generar tres resultados reales con PySpark. |
| `docs/dashboard_etapa2.md` | Documentación de la etapa 2. |

## Requisitos

1. PostgreSQL y MongoDB configurados, con `.env` local y datos cargados.
2. Hadoop operativo, con los seis CSV de `/smartcityce/raw/` y `/smartcityce/processed/`.
3. Dashboard etapa 1 funcionando con Streamlit.
4. **Para ejecutar los análisis de Spark:** una instalación funcional de Apache Spark con el ejecutable `spark-submit`, acceso a HDFS y una versión de Java compatible con la versión de Spark instalada. Este paquete **no instala ni configura Spark**.

## Arranque del dashboard

Desde la raíz de SmartCityCE:

```bash
bash scripts/start_all.sh
```

El script de arranque ya existente inicia PostgreSQL, MongoDB y HDFS, y abre Streamlit. La pestaña HDFS funciona sin Spark instalado. Si el script de arranque no está disponible, inicia manualmente los servicios y ejecuta:

```bash
source .venv/bin/activate
python -m streamlit run dashboard/app.py
```

Accede a <http://localhost:8501>.

## Generar resultados de Spark (solo después de instalar Spark)

Con HDFS accesible y `spark-submit` funcional, ejecuta desde la raíz:

```bash
spark-submit --master 'local[*]' Spark/scripts/generar_resultados.py
```

El script usa los CSV **procesados** en HDFS y genera:

| Carpeta HDFS | Consulta Spark SQL | Visualización |
|---|---|---|
| `/smartcityce/analytics/spark/conteo_sensores/` | `COUNT(*)` por edificio/sensor | Barras, 15 principales |
| `/smartcityce/analytics/spark/mediciones_diarias/` | `COUNT(*)` por día | Serie temporal |
| `/smartcityce/analytics/spark/temperatura_diaria/` | `AVG(temperatura)` por día | Serie temporal °C |

Las salidas CSV son carpetas con archivos `part-*.csv`. La interfaz las descubre y lee de HDFS, sin copiar datasets completos a memoria. **Ejecutar este análisis sobrescribe únicamente esas tres carpetas de resultados**; nunca altera `raw/` ni `processed/`.

Si HDFS está en un equipo distinto o usa otro endpoint, configura `SMARTCITYCE_HDFS_URI` para Spark y `SMARTCITYCE_HDFS_ROOT` en ambos componentes. De forma predeterminada se usa `hdfs://localhost:9000` y `/smartcityce`.

Tras ejecutar Spark, pulsa **Actualizar datos** en Streamlit para mostrar sus resultados. Si Spark aún no está instalado, la pestaña indicará claramente que no hay resultados disponibles; **no presenta datos simulados**.

## Alcance y limitaciones

- Los tres análisis son una **integración inicial** de Spark; no cubren por sí solos todas las consultas exigidas en la rúbrica (correlación, anomalías, eventos geográficos, comparaciones entre años, etc.).
- HDFS muestra tanto fuentes originales como sus transformaciones; no equivale a dos datasets independientes.
- Las fechas de los archivos procesados se interpretan como texto horario local, sin corrección adicional de zonas horarias. No se hacen cruces entre electricidad y clima.
- La columna `value` conserva las unidades originales de BDG2; el análisis eléctrico aquí **cuenta mediciones**, no suma ni atribuye kWh.
- Los resultados Spark deben generarse y verificarse en el entorno real. Esta entrega se validó mediante compilación de sintaxis Python, no ejecutando contra tu clúster.
- La pestaña HDFS necesita que `hdfs` esté en `PATH`; se recomienda ejecutar el dashboard con `scripts/start_all.sh`.
