# Consultas Analíticas con Apache Spark SQL

## 1. Objetivo

La Issue #49 implementa consultas analíticas utilizando Apache Spark SQL sobre el dataset integrado de energía y clima de SmartCityCE.

El objetivo es analizar el comportamiento del consumo eléctrico de los edificios, identificar intervalos de consumo elevado y estudiar su relación con las condiciones meteorológicas.

El procesamiento se realiza directamente sobre los archivos Parquet almacenados en HDFS.

## 2. Fuente de datos

El dataset utilizado corresponde al resultado de la integración de energía y clima desarrollada en la Issue #47.

**Ruta de entrada en HDFS:**

`/smartcityce/curated/energia_clima`

Características del dataset:

| Indicador | Cantidad |
|---|---:|
| Registros | 1.817.156 |
| Edificios | 105 |
| Columnas | 16 |
| Formato | Parquet |

Las consultas utilizan principalmente:

- `timestamp`: fecha y hora de la medición.
- `building_id`: identificador del edificio.
- `value`: valor de la medición energética.
- `temperature_c`: temperatura registrada en grados Celsius.

**Consideración sobre las unidades:** la columna `value` conserva la unidad original de BDG2. No se presupone que todos los valores representen kWh.

## 3. Consultas analíticas implementadas

Se desarrollaron seis consultas mediante Spark SQL.

### 3.1. Consumo total y promedio por edificio

Esta consulta permite conocer el comportamiento general de las mediciones energéticas de cada edificio.

Se agrupan los registros mediante `building_id` y se calculan:

- Cantidad de lecturas.
- Valor total mediante `SUM()`.
- Valor promedio mediante `AVG()`.
- Valor mínimo mediante `MIN()`.
- Valor máximo mediante `MAX()`.

**Consulta SQL:**

```sql
SELECT
    building_id,
    COUNT(*) AS cantidad_lecturas,
    SUM(value) AS valor_total,
    AVG(value) AS valor_promedio,
    MIN(value) AS valor_minimo,
    MAX(value) AS valor_maximo
FROM energia_clima
GROUP BY building_id;
```

**Resultado obtenido:** 105 registros, correspondientes a los 105 edificios.

Ejemplo:

| Indicador | Resultado |
|---|---:|
| Edificio | Panther_education_Aurora |
| Cantidad de lecturas | 17.534 |
| Valor total | 1.761.225,58 |
| Valor promedio | 100,45 |
| Valor mínimo | 0 |
| Valor máximo | 255,5579 |

### 3.2. Agregaciones diarias

Esta consulta permite estudiar la evolución diaria de las mediciones energéticas.

Se agrupan los registros por edificio y fecha, utilizando `CAST(timestamp AS DATE)`.

**Consulta SQL:**

```sql
SELECT
    building_id,
    CAST(timestamp AS DATE) AS fecha,
    COUNT(*) AS cantidad_lecturas,
    SUM(value) AS valor_total,
    AVG(value) AS valor_promedio
FROM energia_clima
GROUP BY
    building_id,
    CAST(timestamp AS DATE);
```

**Resultado obtenido:** 76.162 registros.

Cada registro representa un edificio en una fecha determinada.

### 3.3. Agregaciones mensuales

Esta consulta permite analizar el comportamiento energético a lo largo de los meses.

Se utiliza `DATE_FORMAT()` para obtener el año y mes de cada medición.

**Consulta SQL:**

```sql
SELECT
    building_id,
    DATE_FORMAT(timestamp, 'yyyy-MM') AS mes,
    COUNT(*) AS cantidad_lecturas,
    SUM(value) AS valor_total,
    AVG(value) AS valor_promedio
FROM energia_clima
GROUP BY
    building_id,
    DATE_FORMAT(timestamp, 'yyyy-MM');
```

**Resultado obtenido:** 2.513 registros.

Cada registro representa un edificio durante un mes determinado.

### 3.4. Identificación de intervalos de consumo elevado mediante P95

Para identificar los intervalos de consumo elevado se utiliza el percentil 95 (P95).

El percentil se calcula independientemente para cada edificio, evitando utilizar un único umbral para edificios que pueden presentar escalas de consumo diferentes.

Se utiliza la función `percentile_approx()` de Spark SQL.

**Consulta SQL:**

```sql
WITH umbrales AS (
    SELECT
        building_id,
        percentile_approx(
            value,
            0.95,
            10000
        ) AS umbral_p95
    FROM energia_clima
    WHERE value IS NOT NULL
      AND NOT isnan(value)
    GROUP BY building_id
)
SELECT
    e.timestamp,
    e.building_id,
    e.value,
    u.umbral_p95,
    e.temperature_c
FROM energia_clima e
INNER JOIN umbrales u
    ON e.building_id = u.building_id
WHERE e.value >= u.umbral_p95;
```

**Criterio utilizado:**

Una lectura se considera elevada cuando su valor es mayor o igual al umbral P95 correspondiente a su edificio.

El resultado incluye:

- Fecha y hora.
- Identificador del edificio.
- Valor de la medición.
- Umbral P95 del edificio.
- Temperatura registrada.

**Resultado obtenido:** 92.178 registros.

Esto representa aproximadamente el 5,07 % de las mediciones integradas.

El porcentaje puede superar el 5 % debido a que varias lecturas pueden compartir el mismo valor del umbral.

Estos registros representan valores estadísticamente elevados, pero no necesariamente anomalías, fallos o alertas reales.

### 3.5. Correlación entre consumo y temperatura por edificio

Se utiliza la función `CORR()` de Spark SQL para calcular el coeficiente de correlación de Pearson entre el valor de la medición energética y la temperatura.

La correlación se calcula independientemente para cada edificio.

**Consulta SQL:**

```sql
SELECT
    building_id,
    COUNT(*) AS observaciones,
    AVG(value) AS valor_promedio,
    AVG(temperature_c) AS temperatura_promedio,
    CORR(value, temperature_c) AS correlacion
FROM energia_clima
WHERE value IS NOT NULL
  AND temperature_c IS NOT NULL
  AND NOT isnan(value)
  AND NOT isnan(temperature_c)
GROUP BY building_id;
```

**Resultado obtenido:** 105 registros.

Algunos ejemplos:

| Edificio | Correlación |
|---|---:|
| Panther_lodging_Jorge | 0,5126 |
| Panther_other_Lula | 0,5884 |
| Panther_education_Shelton | 0,0609 |

Los resultados muestran que la relación entre temperatura y consumo varía entre edificios.

### 3.6. Correlación global entre consumo y temperatura

Adicionalmente, se calcula una correlación general utilizando todas las observaciones disponibles.

**Consulta SQL:**

```sql
SELECT
    COUNT(*) AS observaciones,
    AVG(value) AS valor_promedio,
    AVG(temperature_c) AS temperatura_promedio,
    CORR(value, temperature_c) AS correlacion
FROM energia_clima
WHERE value IS NOT NULL
  AND temperature_c IS NOT NULL
  AND NOT isnan(value)
  AND NOT isnan(temperature_c);
```

**Resultados obtenidos:**

| Indicador | Resultado |
|---|---:|
| Observaciones | 1.817.156 |
| Valor promedio | 86,92756 |
| Temperatura promedio | 22,89976 °C |
| Correlación | 0,12907 |

La correlación global es positiva y débil.

Esto indica una asociación lineal positiva pequeña entre el consumo registrado y la temperatura.

No implica causalidad y debe interpretarse considerando las diferencias de escala de consumo entre edificios y el hecho de que las observaciones meteorológicas se comparten entre edificios para un mismo instante.

## 4. Resumen de resultados

| Consulta | Registros generados |
|---|---:|
| Consumo por edificio | 105 |
| Consumo diario | 76.162 |
| Consumo mensual | 2.513 |
| Consumo elevado P95 | 92.178 |
| Correlación por edificio | 105 |
| Correlación global | 1 |

Las seis consultas finalizaron correctamente utilizando Apache Spark SQL.

## 5. Almacenamiento de resultados en HDFS

Los resultados se almacenan en formato Parquet, permitiendo su posterior lectura y procesamiento mediante Apache Spark.

**Directorio principal:**

`/smartcityce/analytics`

La estructura generada es:

```text
analytics/
├── consumo_por_edificio/
├── consumo_diario/
├── consumo_mensual/
├── intervalos_consumo_elevado_p95/
├── correlacion_temperatura_por_edificio/
└── correlacion_temperatura_global/
```

Cada directorio contiene los archivos Parquet correspondientes y el indicador `_SUCCESS`, que confirma que la escritura finalizó correctamente.

## 6. Pruebas automatizadas

Se implementó un conjunto de siete pruebas automatizadas en:

`tests/test_spark_analytics.py`

Las pruebas verifican:

1. Generación de las seis consultas analíticas.
2. Cálculo del consumo total y promedio por edificio.
3. Cálculo de las agregaciones diarias.
4. Cálculo de las agregaciones mensuales.
5. Cálculo independiente del percentil 95 por edificio.
6. Cálculo de la correlación por edificio.
7. Cálculo de la correlación global.

Las pruebas utilizan DataFrames pequeños y controlados, permitiendo verificar los resultados esperados sin depender del dataset completo.

**Resultado obtenido:**

- Pruebas ejecutadas: 7.
- Pruebas aprobadas: 7.
- Pruebas fallidas: 0.

La ejecución finalizó correctamente.

## 7. Procedimiento de ejecución

Para ejecutar las consultas analíticas desde la raíz del repositorio:

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" \
spark-submit Spark/jobs/consultas_analiticas.py
```

Para ejecutar las pruebas automatizadas:

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" \
spark-submit tests/test_spark_analytics.py
```

Para verificar los resultados almacenados en HDFS:

```bash
hdfs dfs -ls -h /smartcityce/analytics
```

Para consultar individualmente los resultados:

```bash
hdfs dfs -ls /smartcityce/analytics/consumo_por_edificio

hdfs dfs -ls /smartcityce/analytics/consumo_diario

hdfs dfs -ls /smartcityce/analytics/consumo_mensual

hdfs dfs -ls /smartcityce/analytics/intervalos_consumo_elevado_p95

hdfs dfs -ls /smartcityce/analytics/correlacion_temperatura_por_edificio

hdfs dfs -ls /smartcityce/analytics/correlacion_temperatura_global
```

Para repetir el procesamiento reemplazando los resultados existentes:

```bash
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" \
spark-submit Spark/jobs/consultas_analiticas.py --overwrite
```

**Nota:** el parámetro `--overwrite` reemplaza los resultados analíticos existentes.

## 8. Consideraciones y limitaciones

Durante el desarrollo de las consultas se consideran las siguientes limitaciones:

- La columna `value` conserva la unidad original de BDG2. No se presupone que represente kWh.
- El percentil 95 identifica lecturas estadísticamente elevadas, pero no constituye un sistema de detección de fallos.
- La correlación de Pearson mide asociación lineal y no demuestra causalidad.
- La correlación global combina edificios con diferentes escalas de consumo.
- Las observaciones meteorológicas se comparten entre edificios cuando corresponden al mismo timestamp.
- Los timestamps se procesan utilizando la zona horaria configurada en Spark: `America/Costa_Rica`.
- La correspondencia temporal y geográfica entre las fuentes debe considerarse al interpretar los resultados.

## 9. Conclusiones

La implementación de consultas analíticas mediante Apache Spark SQL permitió procesar 1.817.156 registros integrados de energía y clima.

Se desarrollaron seis consultas para analizar el consumo por edificio, su comportamiento diario y mensual, identificar intervalos de consumo elevado mediante el percentil 95 y estudiar la relación estadística entre consumo energético y temperatura.

Los resultados muestran diferencias importantes en el comportamiento de los edificios, tanto en sus valores de consumo como en su relación con las condiciones meteorológicas.

La correlación global obtenida fue de aproximadamente 0,12907, indicando una asociación lineal positiva débil. Sin embargo, las correlaciones individuales muestran que esta relación varía considerablemente entre edificios.

Todos los resultados fueron almacenados correctamente en HDFS utilizando el formato Parquet.

Finalmente, las siete pruebas automatizadas finalizaron satisfactoriamente, validando los cálculos principales mediante datos controlados.

Con esto se completa la implementación correspondiente a la Issue #49 del proyecto SmartCityCE.
