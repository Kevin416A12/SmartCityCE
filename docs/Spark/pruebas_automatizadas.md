# Pruebas automatizadas de Hadoop y Spark - SmartCityCE

## 1. Introducción

La Issue #51 tiene como objetivo implementar y automatizar las pruebas de integración, procesamiento e integridad de datos del proyecto SmartCityCE mediante Apache Hadoop y Apache Spark.

Para cumplir este objetivo se desarrolló un conjunto de pruebas que permite verificar el funcionamiento de HDFS, la lectura y escritura de datos, las transformaciones realizadas con Spark, la integración de información energética y meteorológica y las consultas analíticas.

Además, se implementó un ejecutor general que permite ejecutar las validaciones mediante un único comando, facilitando la reproducción de las pruebas por parte de cualquier integrante del equipo.

## 2. Objetivos

Los principales objetivos de la implementación son:

- Verificar la comunicación entre Apache Spark y HDFS.
- Comprobar la escritura y lectura de archivos en HDFS.
- Validar los esquemas y tipos de datos utilizados por Spark.
- Comprobar el funcionamiento de los procesos ETL energético y meteorológico.
- Verificar la integridad de la integración Energía-Clima.
- Comprobar el procesamiento de más de un millón de registros.
- Validar las consultas analíticas implementadas.
- Centralizar las pruebas en un único ejecutor automatizado.

## 3. Entorno de ejecución

Las pruebas se realizaron en el entorno de desarrollo utilizado para el proyecto.

| Componente | Configuración |
|---|---|
| Sistema operativo | Ubuntu 24.04 sobre WSL2 |
| Apache Spark | 3.5.10 |
| Java | OpenJDK 11.0.33.1 |
| Apache Hadoop | Instalación local |
| HDFS | Nodo único |
| DataNodes | 1 |
| CPU disponibles | 8 |
| Memoria RAM | 3.69 GB |
| Ejecución Spark | local[2] |

La infraestructura de Hadoop se encontraba activa durante la ejecución de las pruebas.

## 4. Estructura de las pruebas

Se utilizaron las pruebas existentes del proyecto y se incorporaron dos nuevas pruebas para completar la automatización.

La estructura relevante quedó organizada de la siguiente manera:

    tests/
    ├── test_hdfs.sh
    ├── test_spark_read.py
    ├── test_spark_energy.py
    ├── test_spark_weather.py
    ├── test_spark_integration.py
    ├── test_spark_analytics.py
    ├── test_spark_hdfs_io.py
    ├── test_spark_data_integrity.py
    └── run_spark_tests.sh

También se reutilizó el programa:

    Spark/jobs/verificar_volumen.py

Este permite comprobar independientemente la cantidad de registros almacenados en HDFS.

## 5. Pruebas implementadas

### 5.1. Integridad de archivos HDFS

Archivo: `tests/test_hdfs.sh`

Esta prueba comprueba la correcta transferencia y conservación de los archivos almacenados en HDFS.

Se verifican los seis archivos utilizados por el proyecto:

- `metadata.csv`
- `electricity_cleaned.csv`
- `orlando_weather_2016_2017.csv`
- `buildings.csv`
- `electricity.csv`
- `weather.csv`

Se comprueba que los archivos estén disponibles y que su contenido coincida con los archivos originales.

También se verifica la descarga y comparación de `buildings.csv`.

### 5.2. Lectura y tipado de datos

Archivo: `tests/test_spark_read.py`

Se comprueba la lectura de los datasets de edificios, electricidad y clima almacenados en HDFS.

Las verificaciones contemplan:

- Cantidad de registros.
- Cantidad de columnas.
- Estructura de los esquemas.
- Tipos de datos.
- Conversión de timestamps.
- Lectura correcta de los archivos procesados.

### 5.3. Transformación energética

Archivo: `tests/test_spark_energy.py`

Se comprueba el funcionamiento del ETL energético mediante diferentes escenarios de prueba.

Se verifican las transformaciones relacionadas con:

- Conservación de lecturas válidas.
- Eliminación de valores inválidos.
- Tratamiento de registros duplicados.
- Filtrado de edificios sin medidor eléctrico.
- Incorporación de metadatos.
- Normalización de fechas.
- Tratamiento de valores numéricos.

### 5.4. Transformación meteorológica

Archivo: `tests/test_spark_weather.py`

Se comprueba el funcionamiento del ETL meteorológico.

Las pruebas permiten verificar:

- Conservación de registros válidos.
- Tratamiento de fechas inválidas.
- Eliminación de valores nulos.
- Tratamiento de NaN e infinitos.
- Validación de porcentajes.
- Exclusión de precipitaciones y velocidades negativas.
- Eliminación de duplicados.
- Normalización de timestamps.

### 5.5. Integración Energía-Clima

Archivo: `tests/test_spark_integration.py`

Se comprueba la integración de los datos energéticos y meteorológicos mediante el timestamp.

Se validan los siguientes aspectos:

- Conservación de lecturas coincidentes.
- Incorporación de variables meteorológicas.
- Asociación de las mediciones climáticas con las lecturas energéticas.
- Exclusión de horas sin información meteorológica.
- Tratamiento de timestamps duplicados.
- Conservación de los tipos de datos esperados.

### 5.6. Escritura y lectura Parquet en HDFS

Archivo: `tests/test_spark_hdfs_io.py`

Se implementó una prueba adicional para comprobar las operaciones de escritura y lectura de Spark directamente en HDFS.

El procedimiento consiste en:

1. Crear un DataFrame con cuatro registros de prueba.
2. Escribir los registros en formato Parquet.
3. Comprobar la existencia del directorio de salida.
4. Verificar la creación del archivo `_SUCCESS`.
5. Leer nuevamente los datos desde HDFS.
6. Comparar los registros originales con los recuperados.
7. Eliminar los archivos temporales generados.

La ruta utilizada es:

`/smartcityce/validation/issue51/hdfs_io/`

La prueba utiliza un identificador único para evitar conflictos entre ejecuciones y no modifica los datasets originales.

**Resultado obtenido:**

    Ran 1 test in 14.354s

    OK

La prueba finalizó correctamente.

### 5.7. Integridad de los datos reales

Archivo: `tests/test_spark_data_integrity.py`

Se implementó una prueba adicional que trabaja directamente con los datasets reales almacenados en HDFS.

Se utilizan las siguientes rutas:

- `/smartcityce/curated/energia`
- `/smartcityce/curated/clima`
- `/smartcityce/curated/energia_clima`

Se realizaron siete verificaciones:

1. Disponibilidad de los tres datasets y comprobación de que no estén vacíos.
2. Correspondencia del esquema integrado de 16 columnas.
3. Unicidad de los timestamps meteorológicos.
4. Conservación de la cantidad esperada de registros después del INNER JOIN.
5. Ausencia de lecturas duplicadas por edificio y hora.
6. Ausencia de valores nulos en campos críticos.
7. Correspondencia de los registros integrados con sus fuentes originales.

La última comprobación utiliza operaciones `left_anti` para identificar registros integrados que no tengan correspondencia en sus respectivos datasets de origen.

**Resultado obtenido:**

    Ran 7 tests in 30.243s

    OK

Las siete verificaciones finalizaron correctamente.

### 5.8. Validación del volumen de registros

Archivo: `Spark/jobs/verificar_volumen.py`

Se reutilizó el programa desarrollado para la Issue #48.

Su objetivo es comprobar que el resultado energético almacenado en HDFS contenga al menos un millón de registros.

El programa realiza las siguientes operaciones:

1. Lee el CSV energético original desde HDFS.
2. Lee el resultado Parquet almacenado en HDFS.
3. Cuenta los registros de entrada.
4. Cuenta los registros de salida.
5. Calcula la cantidad de edificios procesados.
6. Comprueba que se alcance el volumen mínimo requerido.
7. Comprueba que el resultado no supere la cantidad de registros de entrada.

**Resultados obtenidos:**

| Indicador | Resultado |
|---|---:|
| Registros de entrada | 1.817.156 |
| Registros de salida | 1.817.156 |
| Registros descartados | 0 |
| Edificios procesados | 105 |
| Mínimo requerido | 1.000.000 |

La ejecución produjo el siguiente mensaje:

    VERIFICACION EXITOSA
    Se almacenaron 1,817,156 registros en HDFS.

Por lo tanto, se cumple satisfactoriamente el requisito de procesamiento de más de un millón de registros.

### 5.9. Consultas analíticas

Archivo: `tests/test_spark_analytics.py`

Se reutilizaron las pruebas de las seis consultas analíticas desarrolladas en la Issue #49.

Las consultas verificadas corresponden a:

1. Consumo por edificio.
2. Consumo diario.
3. Consumo mensual.
4. Intervalos de consumo elevado mediante percentil 95.
5. Correlación entre temperatura y consumo por edificio.
6. Correlación global entre temperatura y consumo.

Se comprueban los resultados esperados mediante datos de prueba.

## 6. Ejecutor general de pruebas

Archivo: `tests/run_spark_tests.sh`

Para facilitar la ejecución de todas las validaciones se desarrolló un script Bash que centraliza las pruebas de Hadoop y Spark.

El ejecutor realiza inicialmente las siguientes comprobaciones:

- Disponibilidad del comando `spark-submit`.
- Disponibilidad del comando `hdfs`.
- Existencia de los datasets procesados.
- Existencia de los datasets curados.
- Existencia del resultado de validación de la Issue #48.
- Existencia de los seis resultados analíticos.

Posteriormente ejecuta las pruebas en el siguiente orden:

| Orden | Prueba |
|---|---|
| 1 | Integridad de archivos HDFS |
| 2 | Escritura y lectura Parquet |
| 3 | Lectura y tipado |
| 4 | Transformación energética |
| 5 | Transformación meteorológica |
| 6 | Integración Energía-Clima |
| 7 | Integridad de datos reales |
| 8 | Validación del volumen de registros |
| 9 | Consultas analíticas |

Cada prueba de Spark se ejecuta individualmente mediante `spark-submit`.

Si alguna etapa falla, el ejecutor detiene el proceso y muestra el resultado correspondiente.

Esto permite identificar rápidamente el componente que presenta algún inconveniente.

## 7. Procedimiento de ejecución

Las pruebas deben ejecutarse desde la raíz del repositorio `SmartCityCE`.

### 7.1. Iniciar Hadoop

Primero se debe iniciar la infraestructura de Hadoop:

```bash
tr -d '\r' < Hadoop/scripts/start_hadoop.sh | bash
```

Comprobar que los procesos estén activos:

```bash
jps
```

Verificar el estado de HDFS:

```bash
hdfs dfsadmin -report
```

### 7.2. Ejecutar la batería de pruebas

Una vez que Hadoop y HDFS estén disponibles, se ejecuta:

```bash
./tests/run_spark_tests.sh
```

El ejecutor utiliza los datasets existentes en HDFS.

No vuelve a ejecutar los procesos ETL ni sobrescribe los resultados analíticos.

### 7.3. Interpretación de los resultados

Cada etapa presenta un encabezado identificando la prueba que se está ejecutando.

Cuando una etapa finaliza correctamente se muestra:

    RESULTADO: OK

Si alguna prueba falla, el ejecutor detiene la ejecución y muestra el error correspondiente.

Cuando todas las etapas terminan correctamente se presenta el mensaje:

    ==========================================
     TODAS LAS PRUEBAS FINALIZARON CORRECTAMENTE
    ==========================================

## 8. Resultados generales

Se ejecutó satisfactoriamente la batería completa de pruebas mediante el ejecutor general.

Los componentes verificados fueron:

| Componente | Resultado |
|---|---|
| Integridad de archivos HDFS | Correcto |
| Escritura y lectura Parquet | Correcto |
| Lectura y tipado Spark | Correcto |
| ETL energético | Correcto |
| ETL meteorológico | Correcto |
| Integración Energía-Clima | Correcto |
| Integridad de datos reales | Correcto |
| Procesamiento de más de un millón de filas | Correcto |
| Consultas analíticas | Correcto |

La ejecución completa finalizó mostrando:

    OK
    RESULTADO: OK

    ==========================================
     TODAS LAS PRUEBAS FINALIZARON CORRECTAMENTE
    ==========================================

Esto confirma que todas las etapas incluidas en el ejecutor general finalizaron satisfactoriamente.

## 9. Consideraciones

Las pruebas se ejecutaron utilizando la infraestructura local de Hadoop y Spark sobre WSL2.

Por lo tanto, los resultados corresponden al entorno de desarrollo utilizado durante el proyecto.

Para reproducir las pruebas es necesario:

- Tener Java instalado.
- Tener Hadoop configurado.
- Mantener HDFS activo.
- Tener Apache Spark instalado.
- Disponer de los datasets procesados y curados.
- Contar con los resultados analíticos generados previamente.

El ejecutor no sustituye los procesos ETL. Su función es comprobar que los resultados existentes y los componentes desarrollados funcionen correctamente.

## 10. Conclusiones

Se implementó satisfactoriamente un conjunto de pruebas automatizadas para verificar los principales componentes de procesamiento distribuido del proyecto SmartCityCE.

Las pruebas permiten comprobar el funcionamiento de HDFS, las operaciones de escritura y lectura, la estructura de los datasets, las transformaciones energéticas y meteorológicas y la integración de ambas fuentes de información.

También se incorporaron verificaciones adicionales sobre los datos reales almacenados en HDFS, permitiendo comprobar la integridad de los registros, la correspondencia con las fuentes originales y la conservación de la cantidad esperada de mediciones.

Se reutilizó la validación de volumen de la Issue #48, que confirmó el procesamiento de 1.817.156 registros energéticos distribuidos entre 105 edificios.

Finalmente, se desarrolló un ejecutor general que permite ejecutar todas las validaciones mediante un único comando, facilitando la reproducción de las pruebas y el mantenimiento del proyecto.

La ejecución completa de la batería finalizó correctamente, sin presentar errores en las etapas verificadas.

Con estos resultados se considera completada la implementación y validación correspondiente a la Issue #51.
