
# Evaluación y optimización del rendimiento de Apache Spark

## 1. Objetivo

La Issue #50 tiene como objetivo evaluar el rendimiento de Apache Spark mediante pruebas experimentales sobre los datasets energéticos del proyecto SmartCityCE.

Se analizaron diferentes configuraciones de lectura, particionamiento y almacenamiento en caché, con el propósito de identificar optimizaciones que reduzcan los tiempos de ejecución sin alterar los resultados.

## 2. Entorno de ejecución

Las pruebas se realizaron utilizando la siguiente configuración:

| Componente | Configuración |
|---|---|
| Sistema operativo | Ubuntu 24.04 sobre WSL2 |
| Apache Spark | 3.5.10 |
| Java | OpenJDK 11.0.33.1 |
| Hadoop | HDFS |
| DataNodes | 1 |
| CPU disponibles | 8 |
| Memoria total | 3.69 GB |
| Memoria disponible inicial | 2.6 GB |
| Master de Spark | local[2] |
| Adaptive Query Execution | Desactivado |

La ejecución se realizó en un entorno local, por lo que los resultados representan el rendimiento de esta configuración y no el de un clúster distribuido de producción.

## 3. Datasets utilizados

Se utilizaron dos representaciones del mismo dataset energético:

**CSV original procesado:**

`/smartcityce/processed/electricity.csv`

Tamaño aproximado: 89.7 MB.

**Parquet curado:**

`/smartcityce/curated/energia`

Compuesto por dos archivos Parquet con compresión Snappy, con un tamaño aproximado conjunto de 11.5 MB.

Ambos datasets contienen 1.817.156 mediciones energéticas.

## 4. Metodología

Se implementó el programa:

`Spark/jobs/benchmark_rendimiento.py`

El benchmark realiza una agregación mensual por edificio utilizando las siguientes operaciones:

- Agrupación por `building_id`.
- Agrupación por mes.
- Conteo de lecturas.
- Suma de los valores.
- Cálculo del promedio.

Se ejecutaron cuatro escenarios:

### Escenario A: CSV sin caché

- Lectura desde CSV.
- 200 particiones de shuffle.
- Sin almacenamiento en caché.

### Escenario B: Parquet sin caché

- Lectura desde Parquet.
- 200 particiones de shuffle.
- Sin almacenamiento en caché.

### Escenario C: Parquet con particionamiento optimizado

- Lectura desde Parquet.
- 8 particiones de shuffle.
- Sin almacenamiento en caché.

### Escenario D: Parquet con caché

- Lectura desde Parquet.
- 8 particiones de shuffle.
- Almacenamiento mediante `MEMORY_AND_DISK`.

Para la ejecución definitiva se utilizaron dos calentamientos y siete mediciones por escenario.

Se utilizó la mediana de las siete mediciones para comparar los resultados.

## 5. Resultados experimentales

Los tiempos medianos obtenidos fueron:

| Escenario | Tiempo mediano |
|---|---:|
| A. CSV, 200 particiones | 6.986 s |
| B. Parquet, 200 particiones | 2.661 s |
| C. Parquet, 8 particiones | 1.177 s |
| D. Parquet con caché | 0.829 s |

### 5.1. Comparación CSV frente a Parquet

La utilización de Parquet redujo el tiempo de ejecución de 6.986 a 2.661 segundos.

La mejora porcentual se calculó mediante:

\[
Mejora =
\frac{T_{CSV}-T_{Parquet}}{T_{CSV}}
\times 100
\]

\[
Mejora =
\frac{6.986-2.661}{6.986}
\times 100
\]

\[
\boxed{Mejora = 61.91\%}
\]

Esto demuestra que Parquet proporciona una ventaja importante para las consultas analíticas realizadas sobre los datos energéticos.

### 5.2. Optimización del particionamiento

Se compararon 200 particiones de shuffle frente a 8.

Los tiempos medianos fueron:

- 200 particiones: 2.661 segundos.
- 8 particiones: 1.177 segundos.

La mejora obtenida fue:

\[
Mejora =
\frac{2.661-1.177}{2.661}
\times 100
\]

\[
\boxed{Mejora = 55.76\%}
\]

La reducción de particiones disminuyó el costo de procesamiento de esta agregación en el entorno local utilizado.

### 5.3. Evaluación del almacenamiento en caché

Se utilizó el nivel de almacenamiento `MEMORY_AND_DISK`.

La materialización de la caché requirió 2.892 segundos.

Una vez materializados los datos, el tiempo mediano de consulta fue de 0.829 segundos, frente a 1.177 segundos sin caché.

La mejora por consulta fue:

\[
Mejora =
\frac{1.177-0.829}{1.177}
\times 100
\]

\[
\boxed{Mejora = 29.61\%}
\]

El ahorro estimado por consulta fue:

\[
Ahorro = 1.177-0.829 = 0.348\ s
\]

El punto de equilibrio se calculó considerando el costo inicial de materialización:

\[
N =
\left\lceil
\frac{2.892}{0.348}
\right\rceil
\]

\[
\boxed{N=9\ consultas}
\]

Por lo tanto, la utilización de caché resulta conveniente cuando se ejecutan múltiples consultas sobre el mismo conjunto de datos.

Este cálculo es una estimación basada en las medianas obtenidas experimentalmente.

## 6. Validación de equivalencia

Para comprobar que las optimizaciones no modificaron los resultados, se compararon las agregaciones producidas por CSV y Parquet.

Los resultados fueron:

| Indicador | Resultado |
|---|---:|
| Grupos CSV | 2.513 |
| Grupos Parquet | 2.513 |
| Claves diferentes | 0 |
| Grupos con diferencias | 0 |
| Equivalencia | Verdadera |

La comparación incluyó el conteo de lecturas, la suma y el promedio de cada grupo.

Los resultados fueron equivalentes en ambos formatos.

## 7. Estabilidad de las mediciones

Los rangos observados durante las siete ejecuciones fueron:

| Escenario | Mínimo | Máximo |
|---|---:|---:|
| CSV | 6.376 s | 8.725 s |
| Parquet | 2.221 s | 3.429 s |
| Parquet optimizado | 1.105 s | 1.286 s |
| Parquet con caché | 0.715 s | 1.204 s |

Se observaron variaciones entre ejecuciones, posiblemente relacionadas con el calentamiento de la JVM, la caché del sistema operativo y la administración de memoria.

Por esta razón se utilizaron las medianas y no una única medición para determinar las mejoras.

## 8. Recomendaciones

A partir de los resultados obtenidos se establecen las siguientes recomendaciones:

1. Utilizar Parquet para los datasets destinados a consultas analíticas.
2. Ajustar `spark.sql.shuffle.partitions` de acuerdo con los recursos disponibles y las características de la operación.
3. Utilizar caché cuando existan consultas repetidas sobre el mismo DataFrame.
4. Evitar almacenar indiscriminadamente grandes conjuntos de datos en memoria.
5. Repetir las pruebas cuando cambien los recursos, la configuración o el volumen de datos.

Para el entorno evaluado, Parquet con ocho particiones de shuffle presentó el mejor equilibrio entre rendimiento y simplicidad de ejecución.

La caché proporcionó una mejora adicional, aunque requiere considerar su costo inicial de materialización.

## 9. Conclusiones

Las pruebas realizadas permitieron identificar mejoras importantes en el procesamiento analítico de los datos energéticos de SmartCityCE.

La utilización de Parquet redujo el tiempo de ejecución en un 61.91 % respecto al CSV original. Por otra parte, la optimización del número de particiones de shuffle produjo una reducción adicional del 55.76 % respecto al escenario Parquet inicial.

El almacenamiento en caché redujo el tiempo mediano de consulta en un 29.61 %, aunque requiere aproximadamente nueve consultas para compensar su costo inicial de materialización bajo las condiciones evaluadas.

Finalmente, se verificó que los cuatro escenarios conservaron resultados equivalentes, obteniéndose 2.513 grupos de agregación sin diferencias entre CSV y Parquet.

En conclusión, se recomienda utilizar Parquet y ajustar el particionamiento de Spark según los recursos disponibles. La caché debe reservarse para escenarios donde se justifique la reutilización frecuente de los datos.
