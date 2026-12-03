
import argparse

from pyspark.sql import SparkSession

from Spark.jobs.lectura_tipado import (
    HDFS_ROOT,
    ELECTRICITY_SCHEMA,
    read_csv,
)


OUTPUT_PATH = (
    "hdfs://localhost:9000/"
    "smartcityce/validation/issue48/energia"
)

MINIMUM_ROWS = 1_000_000


def main():
    parser = argparse.ArgumentParser(
        description="Verificacion del procesamiento de un millon de filas"
    )

    parser.add_argument(
        "--input",
        default=f"{HDFS_ROOT}/electricity.csv",
        help="CSV original de mediciones energeticas"
    )

    parser.add_argument(
        "--output",
        default=OUTPUT_PATH,
        help="Parquet procesado que se desea verificar"
    )

    parser.add_argument(
        "--min-rows",
        type=int,
        default=MINIMUM_ROWS,
        help="Cantidad minima de registros requerida"
    )

    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("SmartCityCE-Verificacion-Millon-Filas")
        .master("local[2]")
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("ERROR")

        print("\n===== VALIDACION DE VOLUMEN SMARTCITYCE =====")

        print("\nLeyendo dataset original...")

        entrada = read_csv(
            spark,
            args.input,
            ELECTRICITY_SCHEMA
        )

        print("\nLeyendo resultado Parquet desde HDFS...")

        salida = spark.read.parquet(args.output)

        columnas_requeridas = {
            "timestamp",
            "building_id",
            "value",
            "site_id",
            "primaryspaceusage",
            "sub_primaryspaceusage",
            "sqm",
            "timezone",
        }

        faltantes = columnas_requeridas - set(salida.columns)

        if faltantes:
            raise ValueError(
                f"Faltan columnas en el resultado: {faltantes}"
            )

        total_entrada = entrada.count()
        total_salida = salida.count()

        edificios = (
            salida.select("building_id")
            .distinct()
            .count()
        )

        descartados = total_entrada - total_salida

        print("\n===== RESULTADOS DE VALIDACION =====")

        print(f"Registros de entrada:    {total_entrada:,}")
        print(f"Registros de salida:     {total_salida:,}")
        print(f"Registros descartados:   {descartados:,}")
        print(f"Edificios procesados:    {edificios}")
        print(f"Minimo requerido:        {args.min_rows:,}")

        print("\nEsquema del resultado:")
        salida.printSchema()

        if total_salida < args.min_rows:
            raise RuntimeError(
                "No se alcanzo el minimo de registros requerido."
            )

        if total_salida > total_entrada:
            raise RuntimeError(
                "El resultado contiene mas registros que la entrada."
            )

        print("\nVERIFICACION EXITOSA")
        print(
            f"Se almacenaron {total_salida:,} registros "
            "en HDFS."
        )

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
