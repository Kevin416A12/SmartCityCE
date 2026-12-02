
# ETL de mediciones energéticas con Apache Spark

## Objetivo

Procesar las mediciones eléctricas del dataset Building Data Genome 2 (BDG2), utilizando Apache Spark para obtener un conjunto de datos limpio, estructurado y preparado para su integración con información meteorológica.

## Datos de entrada

Los archivos se encuentran en HDFS:

- `/smartcityce/processed/electricity.csv`
- `/smartcityce/processed/buildings.csv`

El conjunto contiene 1.817.156 mediciones eléctricas correspondientes a 105 edificios del sitio Panther.

## Transformaciones implementadas

1. **Selección de edificios:** se utilizan únicamente edificios identificados con `electricity = Yes`.
2. **Normalización temporal:** se convierten las fechas al tipo `TimestampType`.
3. **Validación de mediciones:** se eliminan registros con valores nulos, NaN, infinitos o negativos.
4. **Tratamiento de duplicados:** se conserva una sola medición cuando los duplicados tienen el mismo valor. Si existen valores diferentes para un mismo edificio y fecha, se descarta el grupo conflictivo.
5. **Integración de metadatos:** se incorporan el sitio, uso del edificio, superficie y zona horaria.
6. **Almacenamiento:** el resultado se guarda en formato Parquet con compresión Snappy.

## Manejo de valores faltantes

Durante la preparación inicial de los archivos de BDG2 se descartaron 24.964 valores faltantes o inválidos.

El ETL de Spark no descartó registros adicionales durante la ejecución validada.

No se realiza imputación de valores para evitar introducir mediciones artificiales.

## Unidades de medida

La columna `value` conserva los valores originales de BDG2.

No se realizan conversiones de unidades, porque se requiere verificar y documentar la unidad exacta antes de interpretar los resultados como consumo energético en kWh.

## Resultados

| Indicador | Resultado |
|---|---:|
| Lecturas de entrada | 1.817.156 |
| Lecturas de salida | 1.817.156 |
| Registros descartados en Spark | 0 |
| Edificios diferentes | 105 |
| Columnas finales | 8 |
| Pruebas automatizadas | 7 exitosas |

## Salida

El dataset procesado se almacena en:

`hdfs://localhost:9000/smartcityce/curated/energia`

El resultado consiste en dos archivos Parquet comprimidos mediante Snappy.

## Ejecución

Desde la raíz del repositorio, con el entorno PySpark activado:

```bash
python -m Spark.jobs.etl_energia
```

Para reemplazar una salida existente:

```bash
python -m Spark.jobs.etl_energia --overwrite
```

## Pruebas

```bash
python -m unittest discover -s tests -p "test_spark_energy.py" -v
```

Resultado validado:

- 7 pruebas ejecutadas.
- 7 pruebas exitosas.
- Lectura del Parquet confirmada desde HDFS.

## Integración posterior

El dataset generado podrá utilizarse en la issue #47 para integrar mediciones energéticas con información meteorológica y en la issue #49 para realizar consultas analíticas con Spark SQL.

Antes de combinar ambas fuentes será necesario validar la correspondencia temporal y geográfica.

