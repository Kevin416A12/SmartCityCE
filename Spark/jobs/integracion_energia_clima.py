
import argparse

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    countDistinct,
    broadcast,
)

HDFS_CURATED = "hdfs://localhost:9000/smartcityce/curated"

ENERGIA_PATH = f"{HDFS_CURATED}/energia"
CLIMA_PATH = f"{HDFS_CURATED}/clima"
OUTPUT_PATH = f"{HDFS_CURATED}/energia_clima"

# Mantener la misma interpretacion temporal de los
# Parquet generados por los ETL anteriores.
ZONA_HORARIA_SPARK = "America/Costa_Rica"


def integrar_energia_clima(energia, clima):
    """
    Integra mediciones electricas con observaciones
    meteorologicas usando el timestamp registrado.
    """

    columnas_clima = [
        "timestamp",
        "temperature_c",
        "humidity_pct",
        "precipitation_mm",
        "cloud_cover_high_pct",
        "cloud_cover_mid_pct",
        "cloud_cover_low_pct",
        "cloud_cover_pct",
        "wind_speed_kmh",
    ]

    clima_seleccionado = clima.select(
        *columnas_clima
    )

    # Cada timestamp meteorologico debe ser unico
    # para evitar multiplicar lecturas electricas.
    if (
        clima_seleccionado.groupBy("timestamp")
        .count()
        .filter(col("count") > 1)
        .limit(1)
        .count()
        > 0
    ):
        raise ValueError(
            "El dataset meteorologico contiene timestamps duplicados"
        )

    resultado = energia.join(
        broadcast(clima_seleccionado),
        on="timestamp",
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
        "temperature_c",
        "humidity_pct",
        "precipitation_mm",
        "cloud_cover_high_pct",
        "cloud_cover_mid_pct",
        "cloud_cover_low_pct",
        "cloud_cover_pct",
        "wind_speed_kmh",
    )


def main():
    parser = argparse.ArgumentParser(
        description="Integracion de energia y clima con Spark"
    )

    parser.add_argument(
        "--output",
        default=OUTPUT_PATH,
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
    )

    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("SmartCityCE-Integracion-Energia-Clima")
        .master("local[2]")
        .config(
            "spark.sql.session.timeZone",
            ZONA_HORARIA_SPARK,
        )
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("ERROR")

        energia = spark.read.parquet(
            ENERGIA_PATH
        )

        clima = spark.read.parquet(
            CLIMA_PATH
        )

        entrada = energia.count()

        resultado = integrar_energia_clima(
            energia,
            clima,
        )

        salida = resultado.count()

        print("\n===== INTEGRACION ENERGIA Y CLIMA =====")
        print(f"Lecturas de energia: {entrada}")
        print(f"Lecturas integradas: {salida}")
        print(f"Lecturas sin coincidencia: {entrada - salida}")

        print("\nEdificios y horas integradas:")
        resultado.select(
            countDistinct("building_id").alias("edificios"),
            countDistinct("timestamp").alias("horas"),
        ).show()

        print("\nEsquema final:")
        resultado.printSchema()

        print("\nEjemplo de registros:")
        resultado.orderBy(
            "timestamp", "building_id"
        ).show(5, truncate=False)

        modo = (
            "overwrite"
            if args.overwrite
            else "errorifexists"
        )

        resultado.write.mode(modo).parquet(
            args.output
        )

        print(
            f"\nDataset integrado guardado en: {args.output}"
        )

    finally:
        spark.stop()


if __name__ == "__main__":
    main()

