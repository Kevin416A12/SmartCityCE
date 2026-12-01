from pyspark.sql import SparkSession
import logging
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
    IntegerType,
    TimestampType
)
from pyspark.sql.functions import col, to_timestamp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

HDFS_ROOT = "hdfs://localhost:9000/smartcityce/processed"


BUILDINGS_SCHEMA = StructType([
    StructField("building_id", StringType(), True),
    StructField("site_id", StringType(), True),
    StructField("primaryspaceusage", StringType(), True),
    StructField("sub_primaryspaceusage", StringType(), True),
    StructField("sqm", DoubleType(), True),
    StructField("timezone", StringType(), True),
    StructField("electricity", StringType(), True)
])


ELECTRICITY_SCHEMA = StructType([
    StructField("timestamp", StringType(), True),
    StructField("building_id", StringType(), True),
    StructField("value", DoubleType(), True)
])


WEATHER_SCHEMA = StructType([
    StructField("timestamp", StringType(), True),
    StructField("temperature_c", DoubleType(), True),
    StructField("humidity_pct", IntegerType(), True),
    StructField("precipitation_mm", DoubleType(), True),
    StructField("cloud_cover_high_pct", IntegerType(), True),
    StructField("cloud_cover_mid_pct", IntegerType(), True),
    StructField("cloud_cover_low_pct", IntegerType(), True),
    StructField("cloud_cover_pct", IntegerType(), True),
    StructField("wind_speed_kmh", DoubleType(), True)
])


def read_csv(spark, path, schema):
    try:
        logger.info("Leyendo archivo: %s", path)

        df = (
            spark.read
            .option("header", True)
            .option("mode", "FAILFAST")
            .schema(schema)
            .csv(path)
        )

        logger.info("Lectura completada: %s", path)
        return df

    except Exception:
        logger.exception("Error al leer el archivo: %s", path)
        raise


def main():
    spark = (
        SparkSession.builder
        .appName("SmartCityCE-Lectura-Tipado")
        .master("local[*]")
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("WARN")

        buildings = read_csv(
            spark,
            f"{HDFS_ROOT}/buildings.csv",
            BUILDINGS_SCHEMA
        )

        electricity = read_csv(
            spark,
            f"{HDFS_ROOT}/electricity.csv",
            ELECTRICITY_SCHEMA
        )

        weather = read_csv(
            spark,
            f"{HDFS_ROOT}/weather.csv",
            WEATHER_SCHEMA
        )

        electricity = electricity.withColumn(
            "timestamp",
            to_timestamp(col("timestamp"), "yyyy-MM-dd HH:mm:ss")
        )

        weather = weather.withColumn(
            "timestamp",
            to_timestamp(col("timestamp"), "yyyy-MM-dd HH:mm:ss")
        )

        datasets = {
            "Buildings": buildings,
            "Electricity": electricity,
            "Weather": weather
        }

        for name, df in datasets.items():
            print(f"\n===== {name} =====")
            print(f"Filas: {df.count()}")
            print(f"Columnas: {len(df.columns)}")
            df.printSchema()

        print("\nLectura y tipado completados correctamente.")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()