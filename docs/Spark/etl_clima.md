
# ETL meteorológico con Apache Spark

## Objetivo

Procesar los datos meteorológicos de Open-Meteo utilizando Apache Spark, para obtener información limpia y estructurada que permita su posterior integración con las mediciones energéticas de edificios.

## Datos de entrada

El archivo procesado se encuentra en HDFS:

`hdfs://localhost:9000/smartcityce/processed/weather.csv`

Contiene 17.544 observaciones horarias correspondientes al período 2016-2017.

## Variables meteorológicas

- `temperature_c`: temperatura en grados Celsius.
- `humidity_pct`: humedad relativa (%).
- `precipitation_mm`: precipitación (mm).
- `cloud_cover_high_pct`: nubosidad alta (%).
- `cloud_cover_mid_pct`: nubosidad media (%).
- `cloud_cover_low_pct`: nubosidad baja (%).
- `cloud_cover_pct`: nubosidad total (%).
- `wind_speed_kmh`: velocidad del viento (km/h).

## Transformaciones implementadas

1. **Normalización temporal:** conversión de fechas al tipo `TimestampType`.
2. **Validación de registros:** eliminación de fechas inválidas y mediciones nulas, NaN o infinitas.
3. **Validación de porcentajes:** comprobación de que humedad y nubosidad estén entre 0 y 100.
4. **Validación de valores físicos:** eliminación de precipitaciones y velocidades del viento negativas.
5. **Tratamiento de duplicados:** conservación de una sola fila cuando existen observaciones idénticas.
6. **Resolución de conflictos:** descarte de horas con observaciones meteorológicas contradictorias.
7. **Almacenamiento:** escritura del resultado en formato Parquet en HDFS.

No se realiza imputación de valores faltantes para evitar introducir mediciones artificiales.

## Resultados

| Indicador | Resultado |
|---|---:|
| Registros de entrada | 17.544 |
| Registros de salida | 17.544 |
| Registros descartados | 0 |
| Horas únicas | 17.544 |
| Variables meteorológicas | 8 |
| Columnas finales | 9 |
| Pruebas automatizadas | 9 exitosas |

**Primera observación:** 2016-01-01 00:00:00

**Última observación:** 2017-12-31 23:00:00

## Salida en HDFS

`hdfs://localhost:9000/smartcityce/curated/clima`

El resultado se guarda en formato Parquet para facilitar las consultas y transformaciones posteriores.

## Ejecución

Desde la raíz del repositorio, con el entorno PySpark activado:

```bash
python -m Spark.jobs.etl_clima
```

Para reemplazar una salida existente:

```bash
python -m Spark.jobs.etl_clima --overwrite
```

## Pruebas automatizadas

```bash
python -m unittest discover -s tests -p "test_spark_weather.py" -v
```

Se ejecutaron correctamente 9 pruebas que verifican:

- Conservación de registros válidos.
- Eliminación de fechas incorrectas.
- Tratamiento de valores nulos, NaN e infinitos.
- Validación de porcentajes.
- Eliminación de precipitaciones y velocidades negativas.
- Eliminación de duplicados idénticos.
- Descarte de observaciones conflictivas.
- Conversión correcta de fechas.

## Consideraciones para la integración

Los timestamps se conservan como horas locales sin información explícita de zona horaria.

Antes de integrar estos datos con las mediciones energéticas en la issue #47, se deberá verificar la correspondencia temporal entre ambas fuentes.

Los datos meteorológicos corresponden a una ubicación de referencia de Orlando, por lo que también deberá verificarse su correspondencia geográfica con los edificios seleccionados.
