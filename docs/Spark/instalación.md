# Instalación y configuración de Apache Spark

## 1. Objetivo

Configurar Apache Spark y PySpark para integrarlos con Hadoop y HDFS en el proyecto SmartCityCE, permitiendo el procesamiento de datos mediante un entorno local de desarrollo.

La instalación se realizó sobre Ubuntu 24.04 utilizando WSL2 en Windows.

## 2. Versiones utilizadas

| Componente | Versión |
|---|---|
| Sistema operativo | Ubuntu 24.04.5 LTS |
| Java | OpenJDK 11.0.33.1 |
| Hadoop | 3.4.3 |
| Apache Spark | 3.5.10 |
| Scala | 2.12.18 |

Se utilizó la distribución de Apache Spark precompilada para Hadoop 3.

## 3. Requisitos previos

Antes de instalar Spark, se requiere:

- Ubuntu 24.04 instalado mediante WSL2.
- Java 11 instalado y configurado.
- Hadoop 3.4.3 instalado.
- HDFS configurado e inicializado.
- SSH local configurado para permitir el inicio de los servicios de Hadoop.

Para verificar que Java está instalado correctamente, ejecuta:

```bash
java -version
javac -version
```

Para verificar Hadoop:

```bash
hadoop version
hdfs version
```

## 4. Instalación de Apache Spark

Se descargó Apache Spark 3.5.10 desde el repositorio oficial de Apache:

```bash
cd ~
wget https://archive.apache.org/dist/spark/spark-3.5.10/spark-3.5.10-bin-hadoop3.tgz
```

Posteriormente, se extrajo el archivo y se organizó la instalación en la carpeta personal del usuario:

```bash
tar -xzf spark-3.5.10-bin-hadoop3.tgz
mv spark-3.5.10-bin-hadoop3 spark
```

La instalación quedó ubicada en:

```text
$HOME/spark
```

## 5. Configuración de variables de entorno

Se agregaron las siguientes variables al archivo `~/.bashrc`:

```bash
# Spark
export SPARK_HOME="$HOME/spark"
export PATH="$PATH:$SPARK_HOME/bin:$SPARK_HOME/sbin"
```

Para aplicar los cambios:

```bash
source ~/.bashrc
```

Se verificó la instalación mediante:

```bash
spark-submit --version
```

La salida confirmó Apache Spark 3.5.10 utilizando OpenJDK 11.

## 6. Inicio de Hadoop y HDFS

Desde la raíz del repositorio SmartCityCE, se ejecuta el siguiente comando para iniciar los servicios:

```bash
tr -d '\r' < Hadoop/scripts/start_hadoop.sh | bash
```

Se utiliza `tr -d '\r'` para eliminar los caracteres de retorno de carro de los scripts con formato CRLF, sin modificar los archivos originales.

Para verificar los procesos:

```bash
jps
```

Deben aparecer los siguientes servicios:

- NameNode
- DataNode
- SecondaryNameNode

También se verifica el estado de HDFS mediante:

```bash
hdfs dfsadmin -report
```

El reporte debe mostrar al menos un DataNode activo.

## 7. Prueba de funcionamiento de PySpark

Se inició la consola interactiva:

```bash
pyspark
```

Se verificó la versión:

```python
spark.version
```

Resultado esperado:

```text
'3.5.10'
```

Posteriormente, se ejecutó una operación de prueba:

```python
spark.range(5).show()
```

La operación generó correctamente una tabla con cinco registros, demostrando que SparkSession funciona y que PySpark puede ejecutar operaciones.

Para salir de la consola:

```python
exit()
```

## 8. Integración de Spark con HDFS

Para comprobar la comunicación entre Spark y HDFS, se creó un archivo de prueba local:

```bash
echo "SmartCityCE - Prueba de conexion entre Spark y HDFS" > ~/prueba_spark.txt
```

Se creó un directorio en HDFS:

```bash
hdfs dfs -mkdir -p /pruebas
```

Se cargó el archivo:

```bash
hdfs dfs -put -f ~/prueba_spark.txt /pruebas/
```

Se verificó su existencia:

```bash
hdfs dfs -ls /pruebas
```

Posteriormente, desde PySpark se leyó directamente el archivo almacenado en HDFS:

```python
df = spark.read.text("hdfs://localhost:9000/pruebas/prueba_spark.txt")
df.show(truncate=False)
```

La operación mostró correctamente el contenido:

```text
SmartCityCE - Prueba de conexion entre Spark y HDFS
```

Esta prueba confirmó la comunicación entre Apache Spark y HDFS.

## 9. Ejecución de la prueba mediante un script

La prueba de integración también puede ejecutarse mediante el siguiente archivo:

```text
Spark/scripts/prueba_spark_hdfs.py
```

Para ejecutarlo desde la raíz del repositorio:

```bash
spark-submit Spark/scripts/prueba_spark_hdfs.py
```

El script permite comprobar la lectura de un archivo de texto almacenado en HDFS y mostrar la cantidad de registros obtenidos.

## 10. Detención de Hadoop

Para detener los servicios de HDFS desde la raíz del repositorio:

```bash
tr -d '\r' < Hadoop/scripts/stop_hadoop.sh | bash
```

## 11. Resultados de validación

Durante la configuración se realizaron las siguientes verificaciones:

| Prueba | Resultado |
|---|---|
| Instalación de Apache Spark 3.5.10 | Correcto |
| Configuración de Java 11 | Correcto |
| Ejecución de `spark-submit --version` | Correcto |
| Creación de SparkSession | Correcto |
| Ejecución de `spark.range(5).show()` | Correcto |
| Inicio de NameNode y DataNode | Correcto |
| Registro de DataNode en HDFS | Correcto |
| Carga de archivo de prueba en HDFS | Correcto |
| Lectura de archivo HDFS desde Spark | Correcto |

## 12. Consideraciones

La configuración fue probada en un entorno local de Ubuntu 24.04 sobre WSL2.

Hadoop y Spark se ejecutan en modo local para las pruebas de desarrollo e integración. Por lo tanto, esta configuración permite validar el funcionamiento de las herramientas, pero no representa un clúster distribuido entre varias computadoras.

## 13. Ejecución de los trabajos Spark del proyecto

Una vez iniciado Hadoop y cargados los datasets en HDFS, se pueden ejecutar los trabajos de procesamiento de SmartCityCE desde la raíz del repositorio.

Los trabajos deben ejecutarse en el siguiente orden:

### 13.1. ETL de energía

Procesa los datos de electricidad y genera el conjunto depurado:

```bash
spark-submit Spark/jobs/etl_energia.py


Resultado en HDFS:

/smartcityce/curated/energia
13.2. ETL de clima
Procesa los datos meteorológicos y genera el conjunto depurado:
spark-submit Spark/jobs/etl_clima.py


Resultado en HDFS:

/smartcityce/curated/clima
13.3. Integración de energía y clima
Integra los conjuntos depurados de energía y clima mediante sus marcas temporales:
spark-submit Spark/jobs/integracion_energia_clima.py


Resultado en HDFS:

/smartcityce/curated/energia_clima
13.4. Consultas analíticas
Utiliza los datos integrados para generar los resultados de las consultas analíticas:
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" spark-submit Spark/jobs/consultas_analiticas.py


Los resultados se almacenan en:

/smartcityce/analytics/

Cada trabajo debe finalizar correctamente antes de ejecutar el siguiente, ya que los procesos posteriores utilizan los datos generados en las etapas anteriores.