
# Procesamiento de un millón de filas con Apache Spark

## 1. Objetivo

La Issue #48 tiene como objetivo demostrar la capacidad de Apache Spark para procesar al menos 1.000.000 de registros reales del proyecto SmartCityCE.

Para cumplir este objetivo se utilizó el procesamiento de mediciones energéticas desarrollado en la Issue #45, utilizando los datos preparados y almacenados en HDFS.

Se ejecutó el ETL energético, se almacenaron los resultados en formato Parquet y posteriormente se realizó una verificación independiente de los registros almacenados.

## 2. Fuente de datos

El dataset utilizado corresponde a las mediciones eléctricas de Building Data Genome 2.

**Archivo de entrada en HDFS:**

`/smartcityce/processed/electricity.csv`

Los datos se procesan mediante Apache Spark utilizando el esquema tipado definido en:

`Spark/jobs/lectura_tipado.py`

El procesamiento incorpora los metadatos de los edificios mediante la información almacenada en `buildings.csv`.

## 3. Proceso de transformación

Se reutilizó el ETL energético implementado en:

`Spark/jobs/etl_energia.py`

El procesamiento contempla las siguientes operaciones:

1. Lectura de los archivos CSV almacenados en HDFS.
2. Selección de edificios que cuentan con medidor eléctrico.
3. Normalización de identificadores y fechas.
4. Conversión de las fechas a tipo timestamp.
5. Eliminación de registros incompletos o inválidos.
6. Filtrado de valores negativos, infinitos y NaN.
7. Resolución de registros duplicados.
8. Integración de las mediciones con los metadatos de los edificios.
9. Escritura del resultado en formato Parquet.

El resultado conserva las siguientes columnas:

- `timestamp`
- `building_id`
- `value`
- `site_id`
- `primaryspaceusage`
- `sub_primaryspaceusage`
- `sqm`
- `timezone`

La columna `value` conserva la unidad original de BDG2; no se presupone que represente kWh.

## 4. Ejecución del ETL

El procesamiento se ejecutó desde la raíz del repositorio mediante:

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" \
spark-submit Spark/jobs/etl_energia.py \
--output hdfs://localhost:9000/smartcityce/validation/issue48/energia
```

Se utilizó una ruta independiente para almacenar los resultados de la Issue #48, evitando modificar el dataset curado utilizado por otros procesos del proyecto.

## 5. Resultados del procesamiento

La ejecución produjo los siguientes resultados:

| Indicador | Resultado |
|---|---:|
| Registros de entrada | 1.817.156 |
| Registros de salida | 1.817.156 |
| Registros descartados | 0 |
| Edificios procesados | 105 |

La cantidad de registros de salida supera el mínimo de un millón solicitado.

En esta ejecución no se descartaron registros, ya que la cantidad de mediciones de entrada y salida fue equivalente.

## 6. Almacenamiento en HDFS

Los resultados se almacenaron en:

`/smartcityce/validation/issue48/energia`

Se utilizó el formato Parquet con compresión Snappy.

La estructura generada fue:

```text
energia/
├── _SUCCESS
├── part-00000-*.snappy.parquet
└── part-00001-*.snappy.parquet
```

La presencia del archivo `_SUCCESS` confirma que la operación de escritura finalizó correctamente.

Para verificar los archivos almacenados se utilizó:

```bash
hdfs dfs -ls -h /smartcityce/validation/issue48/energia
```

La salida mostró dos archivos Parquet, con tamaños aproximados de 5,7 MB y 5,8 MB.

## 7. Verificación independiente de registros

Para comprobar que los datos quedaron almacenados correctamente se implementó:

`Spark/jobs/verificar_volumen.py`

Este programa realiza las siguientes operaciones:

1. Lee nuevamente el CSV de entrada desde HDFS.
2. Lee el resultado Parquet almacenado en HDFS.
3. Cuenta independientemente los registros de entrada y salida.
4. Cuenta la cantidad de edificios distintos.
5. Comprueba que el resultado contenga al menos un millón de registros.
6. Comprueba que la cantidad de salida no supere la cantidad de entrada.

La verificación se ejecutó mediante:

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" \
spark-submit Spark/jobs/verificar_volumen.py
```

### Resultados de la verificación

| Indicador | Resultado |
|---|---:|
| Registros de entrada | 1.817.156 |
| Registros de salida | 1.817.156 |
| Registros descartados | 0 |
| Edificios procesados | 105 |
| Mínimo requerido | 1.000.000 |

El programa finalizó mostrando:

```text
VERIFICACION EXITOSA
Se almacenaron 1,817,156 registros en HDFS.
```

### Verificación adicional mediante PySpark

También se realizó una lectura independiente del Parquet utilizando la consola interactiva de PySpark:

```python
df = spark.read.parquet(
    "hdfs://localhost:9000/smartcityce/validation/issue48/energia"
)

total = df.count()

print("Registros verificados:", total)
print("¿Supera el millón de registros?:", total >= 1000000)

print(
    "Edificios:",
    df.select("building_id").distinct().count()
)

df.printSchema()
```

Los resultados obtenidos fueron:

```text
Registros verificados: 1817156
¿Supera el millón de registros?: True
Edificios: 105
```

La lectura confirmó que los 1.817.156 registros se encuentran disponibles en HDFS y que el resultado conserva las ocho columnas esperadas.

## 8. Resumen de cumplimiento

| Requisito | Estado |
|---|---|
| Ejecutar procesamiento energético con Spark | Completado |
| Procesar al menos un millón de registros | Completado |
| Registrar entradas y salidas | Completado |
| Guardar los resultados en HDFS | Completado |
| Documentar comandos y evidencias | Completado |

## 9. Conclusiones

Se logró procesar satisfactoriamente un total de 1.817.156 mediciones energéticas utilizando Apache Spark, superando el mínimo de un millón de registros establecido por la Issue #48.

El procesamiento incorporó los metadatos de 105 edificios y produjo un dataset estructurado de ocho columnas, almacenado en HDFS mediante archivos Parquet con compresión Snappy.

La verificación independiente confirmó que los 1.817.156 registros almacenados pueden recuperarse correctamente y que no se presentaron pérdidas de registros durante esta ejecución.

Además, se comprobó la integridad de la escritura mediante el archivo `_SUCCESS` y una lectura posterior desde PySpark.

Con estos resultados se demuestra la capacidad de Apache Spark para procesar y almacenar un volumen superior al millón de registros utilizando los datos reales del proyecto SmartCityCE.

La implementación y documentación correspondiente a la Issue #48 quedan completadas.
