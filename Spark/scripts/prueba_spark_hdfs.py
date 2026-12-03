
from pyspark.sql import SparkSession
import sys

HDFS_FILE = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "hdfs://localhost:9000/pruebas/prueba_spark.txt"
)


def main():
    spark = (
        SparkSession.builder
        .appName("SmartCityCE-Prueba-HDFS")
        .master("local[*]")
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("WARN")

        print(f"Version de Spark: {spark.version}")
        print(f"Leyendo archivo: {HDFS_FILE}")

        df = spark.read.text(HDFS_FILE)

        print("Contenido encontrado en HDFS:")
        df.show(truncate=False)

        print(f"Cantidad de registros: {df.count()}")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
