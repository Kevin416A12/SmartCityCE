
import argparse
import logging
from pyspark.sql.functions import min as spark_min, max as spark_max

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    isnan,
    to_timestamp,
    trim,
)
from pyspark.sql.types import TimestampType

from Spark.jobs.lectura_tipado import (
    HDFS_ROOT,
    BUILDINGS_SCHEMA,
    ELECTRICITY_SCHEMA,
    read_csv,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)

OUTPUT_PATH = "hdfs://localhost:9000/smartcityce/curated/energia"


def transformar_energia(electricity, buildings):
    """Limpia las lecturas y agrega metadatos de edificios."""

    # Seleccionar edificios que tienen medidor electrico.
    edificios = (
        buildings
        .filter(col("electricity") == "Yes")
        .select(
            "building_id",
            "site_id",
            "primaryspaceusage",
            "sub_primaryspaceusage",
            "sqm",
            "timezone",
        )
        .dropDuplicates(["building_id"])
    )

    # Normalizar identificadores, fechas y valores.
    lecturas = (
        electricity
        .withColumn("building_id", trim(col("building_id")))
        .withColumn(
            "timestamp",
            to_timestamp(col("timestamp"), "yyyy-MM-dd HH:mm:ss"),
        )
    )

    # Descartar registros incompletos o invalidos.
    lecturas = lecturas.filter(
        col("timestamp").isNotNull()
        & col("building_id").isNotNull()
        & (col("building_id") != "")
        & col("value").isNotNull()
        & (~isnan(col("value")))
        & (col("value") >= 0)
        & (col("value") != float("inf"))
    )

    # Resolver duplicados de manera determinista.
    # Repetidos identicos: conservar una lectura.
    # Repetidos conflictivos: descartar el grupo completo.
    lecturas = (
        lecturas
        .groupBy("building_id", "timestamp")
        .agg(
            spark_min("value").alias("valor_min"),
            spark_max("value").alias("valor_max"),
        )
        .filter(col("valor_min") == col("valor_max"))
        .select(
            "building_id",
            "timestamp",
            col("valor_min").alias("value"),
        )
    )

    # Relacionar las lecturas con sus metadatos.
    resultado = lecturas.join(
        edificios,
        on="building_id",
        how="inner",
    )

    return resultado.select(
        "timestamp",
        "building_id",
        "value",
        "site_id",
        "primaryspaceusage",
        "sub_primaryspaceusage",
        "sqm",
        "timezone",
    )


def main():
    parser = argparse.ArgumentParser(
        description="ETL de mediciones energeticas SmartCityCE"
    )
    parser.add_argument(
        "--output",
        default=OUTPUT_PATH,
        help="Directorio de salida del dataset Parquet",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Permitir reemplazar un resultado anterior",
    )
    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("SmartCityCE-ETL-Energia")
        .master("local[2]")
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("ERROR")

        electricity = read_csv(
            spark,
            f"{HDFS_ROOT}/electricity.csv",
            ELECTRICITY_SCHEMA,
        )

        buildings = read_csv(
            spark,
            f"{HDFS_ROOT}/buildings.csv",
            BUILDINGS_SCHEMA,
        )

        entrada = electricity.count()

        energia_limpia = transformar_energia(
            electricity,
            buildings,
        )

        salida = energia_limpia.count()

        print("\n===== RESULTADOS ETL ENERGETICO =====")
        print(f"Lecturas de entrada: {entrada}")
        print(f"Lecturas de salida:  {salida}")
        print(f"Lecturas descartadas: {entrada - salida}")

        print("\nEsquema final:")
        energia_limpia.printSchema()

        print("\nMuestra de registros:")
        energia_limpia.show(5, truncate=False)

        modo = "overwrite" if args.overwrite else "errorifexists"

        energia_limpia.write.mode(modo).parquet(
            args.output
        )

        print(f"\nDataset guardado en: {args.output}")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()

