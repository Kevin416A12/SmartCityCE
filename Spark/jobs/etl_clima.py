
import argparse

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    isnan,
    struct,
    countDistinct,
    to_timestamp,
)

from Spark.jobs.lectura_tipado import (
    HDFS_ROOT,
    WEATHER_SCHEMA,
    read_csv,
)


OUTPUT_PATH = "hdfs://localhost:9000/smartcityce/curated/clima"

VARIABLES_CLIMA = [
    "temperature_c",
    "humidity_pct",
    "precipitation_mm",
    "cloud_cover_high_pct",
    "cloud_cover_mid_pct",
    "cloud_cover_low_pct",
    "cloud_cover_pct",
    "wind_speed_kmh",
]

VARIABLES_PORCENTAJE = [
    "humidity_pct",
    "cloud_cover_high_pct",
    "cloud_cover_mid_pct",
    "cloud_cover_low_pct",
    "cloud_cover_pct",
]

VARIABLES_NO_NEGATIVAS = [
    "precipitation_mm",
    "wind_speed_kmh",
]


def transformar_clima(weather):
    # Convertir fechas al tipo timestamp.
    clima = weather.withColumn(
        "timestamp",
        to_timestamp(
            col("timestamp"),
            "yyyy-MM-dd HH:mm:ss"
        )
    )

    # Eliminar fechas nulas o incorrectas.
    clima = clima.filter(
        col("timestamp").isNotNull()
    )

    # Descartar mediciones nulas, NaN o infinitas.
    # No se imputan valores meteorologicos.
    for variable in VARIABLES_CLIMA:
        clima = clima.filter(
            col(variable).isNotNull()
            & (~isnan(col(variable)))
            & (col(variable) > float("-inf"))
            & (col(variable) < float("inf"))
        )

    # Validar porcentajes entre 0 y 100.
    for variable in VARIABLES_PORCENTAJE:
        clima = clima.filter(
            (col(variable) >= 0)
            & (col(variable) <= 100)
        )

    # Precipitacion y viento no pueden ser negativos.
    for variable in VARIABLES_NO_NEGATIVAS:
        clima = clima.filter(
            col(variable) >= 0
        )

    # Eliminar filas completamente repetidas.
    clima = clima.dropDuplicates(
        ["timestamp"] + VARIABLES_CLIMA
    )

    # Detectar horas con mediciones contradictorias.
    conflictos = (
        clima
        .groupBy("timestamp")
        .agg(
            countDistinct(
                struct(
                    *[col(v) for v in VARIABLES_CLIMA]
                )
            ).alias("versiones")
        )
        .filter(col("versiones") > 1)
        .select("timestamp")
    )

    # Descartar todas las lecturas de horas conflictivas.
    clima = clima.join(
        conflictos,
        on="timestamp",
        how="left_anti"
    )

    return clima.select(
        "timestamp",
        *VARIABLES_CLIMA
    )


def main():
    parser = argparse.ArgumentParser(
        description="ETL meteorologico con Apache Spark"
    )

    parser.add_argument(
        "--output",
        default=OUTPUT_PATH
    )

    parser.add_argument(
        "--overwrite",
        action="store_true"
    )

    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("SmartCityCE-ETL-Clima")
        .master("local[2]")
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("ERROR")

        weather = read_csv(
            spark,
            f"{HDFS_ROOT}/weather.csv",
            WEATHER_SCHEMA
        )

        entrada = weather.count()

        clima_limpio = transformar_clima(weather)

        salida = clima_limpio.count()

        print("\n===== RESULTADOS ETL METEOROLOGICO =====")
        print(f"Registros de entrada: {entrada}")
        print(f"Registros de salida:  {salida}")
        print(f"Registros descartados: {entrada - salida}")

        print("\nEsquema final:")
        clima_limpio.printSchema()

        print("\nMuestra de registros:")
        clima_limpio.orderBy("timestamp").show(
            5,
            truncate=False
        )

        modo = (
            "overwrite"
            if args.overwrite
            else "errorifexists"
        )

        clima_limpio.write.mode(modo).parquet(
            args.output
        )

        print(f"\nDataset guardado en: {args.output}")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()

