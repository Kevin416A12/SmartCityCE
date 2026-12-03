
# SmartCityCE — Flujo completo de Hadoop y Spark

## 1. Objetivo

Esta guía documenta el orden de ejecución del flujo de procesamiento de datos de SmartCityCE utilizando Apache Hadoop, HDFS y Apache Spark.

El procedimiento permite reproducir el procesamiento desde la descarga y preparación de los datasets hasta la generación de resultados analíticos y la ejecución de las pruebas automatizadas.

Todos los comandos deben ejecutarse desde la raíz del repositorio `SmartCityCE`, salvo que se indique lo contrario.

## 2. Requisitos previos

Antes de iniciar el procesamiento, se requiere tener instalado y configurado:

| Componente | Versión utilizada |
|---|---|
| Sistema operativo | Ubuntu 24.04.5 LTS sobre WSL2 |
| Java | OpenJDK 11 |
| Hadoop | 3.4.3 |
| Apache Spark | 3.5.10 |
| Python | Python 3 |
| HDFS | Nodo único en modo pseudodistribuido |

También es necesario contar con los datasets originales de BDG2 y Open-Meteo.

Para conocer los procedimientos detallados de instalación:

- [Instalación de Hadoop](Hadoop/instalacion.md).
- [Instalación y configuración de Spark](Spark/instalación.md).

## 3. Descargar y preparar los datasets

El primer paso consiste en obtener los datasets originales utilizados por el proyecto.

Desde la raíz del repositorio, ejecutar:

    python3 scripts/download_datasets.py

Posteriormente, preparar los archivos para su almacenamiento en HDFS:

    python3 Hadoop/scripts/prepare_datasets.py

Este proceso genera tres archivos procesados:

- `data/processed/hadoop/buildings.csv`
- `data/processed/hadoop/electricity.csv`
- `data/processed/hadoop/weather.csv`

Los archivos originales se conservan en sus respectivos directorios dentro de `data/raw/`.

Para conocer los detalles de preparación y transformación, consultar:

- [Documentación de datasets de Hadoop](Hadoop/datasets.md).

## 4. Iniciar Hadoop y cargar los datos en HDFS

### 4.1. Iniciar Hadoop

Antes de utilizar Spark, se deben iniciar los servicios de HDFS:

    tr -d '\r' < Hadoop/scripts/start_hadoop.sh | bash

El entorno debe contar con un NameNode y al menos un DataNode activo.

### 4.2. Cargar los datasets

Una vez iniciado HDFS, ejecutar:

    bash Hadoop/scripts/load_hdfs.sh

El script carga los archivos originales y procesados en el directorio `/smartcityce/`.

La estructura principal queda organizada de la siguiente manera:

    /smartcityce/
    ├── raw/
    │   ├── bdg2/
    │   └── open_meteo/
    └── processed/
        ├── buildings.csv
        ├── electricity.csv
        └── weather.csv

### 4.3. Verificar los archivos

Para consultar la estructura almacenada:

    hdfs dfs -ls -R /smartcityce

Para comprobar la integridad de los archivos:

    bash tests/test_hdfs.sh

Esta prueba compara los archivos locales con los almacenados en HDFS.

## 5. Ejecutar los trabajos de Apache Spark

Una vez que los datasets estén disponibles en HDFS, se ejecutan los trabajos Spark.

Antes de ejecutar los trabajos, configurar la ruta de importación del proyecto:

    export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"

Los procesos deben ejecutarse en el siguiente orden.

### 5.1. ETL de energía

Archivo: `Spark/jobs/etl_energia.py`

Lee las mediciones eléctricas y los metadatos de edificios, realiza las transformaciones correspondientes y genera el conjunto depurado.

Comando:

    spark-submit Spark/jobs/etl_energia.py

Resultado:

`/smartcityce/curated/energia`

Documentación: [ETL de energía](Spark/etl_energia.md).

### 5.2. ETL de clima

Archivo: `Spark/jobs/etl_clima.py`

Procesa los registros meteorológicos, valida sus valores y genera el conjunto depurado.

Comando:

    spark-submit Spark/jobs/etl_clima.py

Resultado:

`/smartcityce/curated/clima`

Documentación: [ETL de clima](Spark/etl_clima.md).

### 5.3. Validación de volumen de la Issue #48

Esta etapa utiliza el ETL energético para generar una salida independiente destinada a comprobar el procesamiento de más de un millón de registros.

Ejecutar:

    spark-submit Spark/jobs/etl_energia.py --output hdfs://localhost:9000/smartcityce/validation/issue48/energia

Posteriormente, ejecutar la verificación:

    spark-submit Spark/jobs/verificar_volumen.py

El resultado se almacena en:

`/smartcityce/validation/issue48/energia`

La validación comprueba la cantidad de registros de entrada y salida y exige un mínimo de un millón de registros.

Documentación: [Procesamiento de un millón de filas](Spark/procesamiento_millon_filas.md).

### 5.4. Integración de energía y clima

Archivo: `Spark/jobs/integracion_energia_clima.py`

Integra los datos depurados de energía y clima mediante sus marcas temporales.

Este trabajo necesita que los dos ETL anteriores hayan generado correctamente sus resultados.

Comando:

    spark-submit Spark/jobs/integracion_energia_clima.py

Resultado:

`/smartcityce/curated/energia_clima`

Documentación: [Integración de energía y clima](Spark/integracion_energia_clima.md).

### 5.5. Consultas analíticas

Archivo: `Spark/jobs/consultas_analiticas.py`

Utiliza el conjunto integrado para ejecutar las seis consultas analíticas del proyecto.

Comando:

    spark-submit Spark/jobs/consultas_analiticas.py

Los resultados se almacenan en:

`/smartcityce/analytics/`

Se generan los siguientes directorios:

- `consumo_por_edificio`
- `consumo_diario`
- `consumo_mensual`
- `intervalos_consumo_elevado_p95`
- `correlacion_temperatura_por_edificio`
- `correlacion_temperatura_global`

Documentación: [Consultas analíticas](Spark/consultas_analiticas.md).

## 6. Consultar los resultados almacenados en HDFS

Para consultar los directorios generados durante el procesamiento:

    hdfs dfs -ls -R /smartcityce/curated

Para consultar los resultados analíticos:

    hdfs dfs -ls -h /smartcityce/analytics

Para consultar el tamaño de los resultados:

    hdfs dfs -du -h /smartcityce/analytics

También es posible leer individualmente un resultado Parquet mediante PySpark.

Iniciar la consola:

    pyspark

Leer, por ejemplo, el resultado del consumo por edificio:

    df = spark.read.parquet("hdfs://localhost:9000/smartcityce/analytics/consumo_por_edificio")
    df.show(truncate=False)

Para consultar el esquema:

    df.printSchema()

Para salir:

    exit()

## 7. Ejecutar las pruebas automatizadas

Las pruebas automatizadas permiten verificar la integridad de HDFS, la lectura y escritura de datos, las transformaciones, la integración y las consultas analíticas.

Antes de ejecutar la batería completa, deben existir los siguientes resultados:

- Datasets procesados de edificios, electricidad y clima.
- ETL de energía.
- ETL de clima.
- Dataset integrado de energía y clima.
- Resultado de validación de volumen de la Issue #48.
- Los seis resultados analíticos.

Una vez completado el procesamiento, ejecutar:

    ./tests/run_spark_tests.sh

El ejecutor comprueba primero la disponibilidad de los comandos y los resultados requeridos en HDFS.

Posteriormente ejecuta las pruebas de Hadoop y Spark en el orden definido en el script.

**Importante:** el ejecutor de pruebas no genera los resultados ETL ni ejecuta nuevamente las consultas analíticas. Su función es verificar los resultados que ya deben existir.

Documentación: [Pruebas automatizadas](Spark/pruebas_automatizadas.md).

## 8. Reejecución de trabajos

Los trabajos Spark utilizan `errorifexists` como comportamiento predeterminado para evitar reemplazar resultados existentes accidentalmente.

Cuando sea necesario generar nuevamente un resultado, los trabajos ETL e integración admiten el parámetro:

    --overwrite

Por ejemplo:

    spark-submit Spark/jobs/etl_energia.py --overwrite

Para las consultas analíticas:

    spark-submit Spark/jobs/consultas_analiticas.py --overwrite

Este parámetro reemplaza los resultados existentes en la ruta de salida correspondiente.

Si se modifica un resultado de una etapa anterior, también deben volver a ejecutarse las etapas posteriores que dependen de él.

## 9. Errores conocidos y limitaciones

Durante la configuración y ejecución del proyecto deben considerarse los siguientes aspectos:

### 9.1. Formato de los scripts Bash

Algunos scripts pueden presentar problemas por caracteres de retorno de carro cuando se guardan con formato CRLF.

Para iniciar Hadoop se utiliza:

    tr -d '\r' < Hadoop/scripts/start_hadoop.sh | bash

### 9.2. Dependencia de HDFS

Los trabajos Spark leen y escriben datos directamente en HDFS.

Por lo tanto, Hadoop debe estar iniciado y HDFS debe estar disponible antes de ejecutar los trabajos.

### 9.3. Resultados existentes

Los trabajos no reemplazan automáticamente los resultados anteriores.

Si una ruta de salida ya existe, debe utilizarse `--overwrite` cuando se desee reemplazarla.

### 9.4. Entorno de ejecución

La configuración documentada utiliza WSL2 con Ubuntu 24.04 y ejecuta Hadoop y Spark en un único equipo.

Por lo tanto, las pruebas realizadas no representan un clúster distribuido entre varias computadoras ni un entorno de producción.

### 9.5. Interpretación de los datos

La columna `value` conserva la unidad original de BDG2. No debe interpretarse automáticamente como kWh.

Además, los timestamps de las fuentes requieren considerar sus zonas horarias y limitaciones de correspondencia temporal antes de realizar interpretaciones físicas de los resultados.

### 9.6. Recursos disponibles

El rendimiento de Spark depende de la memoria, CPU y configuración disponibles en el equipo.

Los resultados de rendimiento documentados corresponden al entorno local utilizado durante las pruebas.

Documentación adicional: [Evaluación y rendimiento de Spark](Spark/rendimiento_spark.md).

## 10. Resumen del flujo completo

El orden general de ejecución de SmartCityCE es:

    Descargar datasets
            |
            v
    Preparar datasets
            |
            v
    Iniciar Hadoop y HDFS
            |
            v
    Cargar datasets en HDFS
            |
            v
    Ejecutar ETL de energía
            |
            v
    Ejecutar ETL de clima
            |
            v
    Validar volumen de la Issue #48
            |
            v
    Integrar energía y clima
            |
            v
    Ejecutar consultas analíticas
            |
            v
    Consultar resultados
            |
            v
    Ejecutar pruebas automatizadas

Al completar estas etapas se habrá reproducido el flujo de procesamiento y validación de Hadoop y Spark del proyecto SmartCityCE.
