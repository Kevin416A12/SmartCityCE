
# Integración de energía y clima con Apache Spark

## Objetivo

Integrar las mediciones eléctricas del dataset Building Data Genome 2 (BDG2) con las observaciones meteorológicas obtenidas de Open-Meteo, utilizando Apache Spark.

El resultado permite analizar las mediciones energéticas junto con variables como temperatura, humedad, precipitación, nubosidad y velocidad del viento.

## Datos de entrada

Se utilizan los resultados de los ETL de las issues #45 y #46, almacenados en HDFS:

- Energía: `hdfs://localhost:9000/smartcityce/curated/energia`
- Clima: `hdfs://localhost:9000/smartcityce/curated/clima`

### Características

| Dataset | Registros | Características |
|---|---:|---|
| Energía | 1.817.156 | Mediciones eléctricas de 105 edificios |
| Clima | 17.544 | Observaciones meteorológicas horarias |

Ambas fuentes cubren el período comprendido entre el 1 de enero de 2016 y el 31 de diciembre de 2017.

## Proceso de integración

Se realiza un `INNER JOIN` utilizando la columna `timestamp` como clave de relación.

Cada medición eléctrica se asocia con las observaciones meteorológicas correspondientes a la misma hora registrada.

Antes del JOIN se verifica que los timestamps del dataset meteorológico sean únicos, para evitar multiplicar las mediciones energéticas.

La integración utiliza `broadcast()` para distribuir el dataset meteorológico, de menor tamaño, entre los ejecutores de Spark.

## Manejo temporal

Los archivos de entrada contienen timestamps originalmente registrados como horas locales, sin información explícita de zona horaria.

Durante la preparación y ejecución de los ETL anteriores, Spark interpretó las fechas utilizando la zona horaria de la sesión.

Para mantener la interpretación temporal de los Parquet existentes, el job de integración configura:

```python
.config(
    "spark.sql.session.timeZone",
    "America/Costa_Rica"
)
```

Esta configuración permite conservar la correspondencia observada entre las horas registradas en los dos conjuntos de datos.

**Limitación:** esta integración no constituye una conversión validada a UTC ni demuestra que ambos conjuntos representen exactamente los mismos instantes físicos.

Los edificios están asociados con `US/Eastern` y los datos meteorológicos corresponden a una ubicación de referencia de Orlando.

Antes de realizar análisis sensibles al horario real, se deberá validar la correspondencia de las fuentes y considerar los cambios de horario de verano.

## Resultados

| Indicador | Resultado |
|---|---:|
| Mediciones energéticas de entrada | 1.817.156 |
| Registros integrados | 1.817.156 |
| Lecturas sin coincidencia | 0 |
| Edificios distintos | 105 |
| Horas distintas con mediciones | 17.534 |
| Columnas del resultado | 16 |
| Registros sin temperatura | 0 |
| Pruebas automatizadas | 7 exitosas |

La diferencia entre las 17.544 horas disponibles de clima y las 17.534 horas con mediciones energéticas no representa una pérdida de lecturas durante el JOIN.

## Salida

El dataset integrado se almacena en formato Parquet:

`hdfs://localhost:9000/smartcityce/curated/energia_clima`

Contiene las mediciones energéticas, los metadatos de los edificios y las ocho variables meteorológicas.

## Ejecución

Desde la raíz del repositorio, con el entorno PySpark activado:

```bash
python -m Spark.jobs.integracion_energia_clima
```

Para reemplazar una salida existente:

```bash
python -m Spark.jobs.integracion_energia_clima --overwrite
```

## Pruebas automatizadas

```bash
python -m unittest discover -s tests -p "test_spark_integration.py" -v
```

Se ejecutaron 7 pruebas exitosas para verificar:

- Conservación de lecturas coincidentes.
- Conservación de identificadores de edificios.
- Incorporación de variables meteorológicas.
- Asociación de mediciones con el clima por hora.
- Exclusión de horas sin observaciones meteorológicas.
- Rechazo de timestamps meteorológicos duplicados.
- Conservación del tipo `TimestampType`.

## Verificación del resultado

Se leyó nuevamente el Parquet desde HDFS con Spark y se confirmó:

- 1.817.156 registros.
- 105 edificios.
- 17.534 timestamps distintos.
- 16 columnas.
- Ningún registro sin temperatura.

## Uso posterior

El resultado permitirá desarrollar las consultas analíticas de Spark SQL y comprobar el procesamiento de más de un millón de registros en las siguientes issues del Sprint 2.

No debe interpretarse la columna `value` directamente como kWh hasta verificar su unidad de medida.
