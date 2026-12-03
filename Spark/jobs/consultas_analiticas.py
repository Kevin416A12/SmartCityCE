
import argparse

from pyspark.sql import SparkSession
from pyspark.sql.functions import col


INPUT_PATH = (
    "hdfs://localhost:9000/"
    "smartcityce/curated/energia_clima"
)

OUTPUT_ROOT = (
    "hdfs://localhost:9000/"
    "smartcityce/analytics"
)

ZONA_HORARIA_SPARK = "America/Costa_Rica"

COLUMNAS_REQUERIDAS = {
    "timestamp",
    "building_id",
    "value",
    "temperature_c",
}


def construir_consultas(spark, datos):
    """
    Construye las consultas analiticas utilizando Spark SQL.
    """

    datos.createOrReplaceTempView("energia_clima")

    resultados = {}

    # 1. Consumo total y promedio por edificio.
    resultados["consumo_por_edificio"] = spark.sql("""
        SELECT
            building_id,
            COUNT(*) AS cantidad_lecturas,
            SUM(value) AS valor_total,
            AVG(value) AS valor_promedio,
            MIN(value) AS valor_minimo,
            MAX(value) AS valor_maximo
        FROM energia_clima
        GROUP BY building_id
    """)

    # 2. Agregaciones diarias por edificio.
    resultados["consumo_diario"] = spark.sql("""
        SELECT
            building_id,
            CAST(timestamp AS DATE) AS fecha,
            COUNT(*) AS cantidad_lecturas,
            SUM(value) AS valor_total,
            AVG(value) AS valor_promedio
        FROM energia_clima
        GROUP BY
            building_id,
            CAST(timestamp AS DATE)
    """)

    # 3. Agregaciones mensuales por edificio.
    resultados["consumo_mensual"] = spark.sql("""
        SELECT
            building_id,
            DATE_FORMAT(timestamp, 'yyyy-MM') AS mes,
            COUNT(*) AS cantidad_lecturas,
            SUM(value) AS valor_total,
            AVG(value) AS valor_promedio
        FROM energia_clima
        GROUP BY
            building_id,
            DATE_FORMAT(timestamp, 'yyyy-MM')
    """)

    # 4. Identificacion de intervalos con consumo elevado.
    # El umbral P95 se calcula independientemente
    # para cada edificio.
    resultados["intervalos_consumo_elevado_p95"] = spark.sql("""
        WITH umbrales AS (
            SELECT
                building_id,
                percentile_approx(
                    value,
                    0.95,
                    10000
                ) AS umbral_p95
            FROM energia_clima
            WHERE value IS NOT NULL
              AND NOT isnan(value)
            GROUP BY building_id
        )
        SELECT
            e.timestamp,
            e.building_id,
            e.value,
            u.umbral_p95,
            e.temperature_c
        FROM energia_clima e
        INNER JOIN umbrales u
            ON e.building_id = u.building_id
        WHERE e.value >= u.umbral_p95
    """)

    # 5. Correlacion entre consumo y temperatura por edificio.
    resultados["correlacion_temperatura_por_edificio"] = spark.sql("""
        SELECT
            building_id,
            COUNT(*) AS observaciones,
            AVG(value) AS valor_promedio,
            AVG(temperature_c) AS temperatura_promedio,
            CORR(value, temperature_c) AS correlacion
        FROM energia_clima
        WHERE value IS NOT NULL
          AND temperature_c IS NOT NULL
          AND NOT isnan(value)
          AND NOT isnan(temperature_c)
        GROUP BY building_id
    """)

    # 6. Correlacion global entre consumo y temperatura.
    resultados["correlacion_temperatura_global"] = spark.sql("""
        SELECT
            COUNT(*) AS observaciones,
            AVG(value) AS valor_promedio,
            AVG(temperature_c) AS temperatura_promedio,
            CORR(value, temperature_c) AS correlacion
        FROM energia_clima
        WHERE value IS NOT NULL
          AND temperature_c IS NOT NULL
          AND NOT isnan(value)
          AND NOT isnan(temperature_c)
    """)

    return resultados


def ruta_existe(spark, ruta):
    """Comprueba si una ruta existe en el sistema de archivos Hadoop."""

    hadoop_path = spark._jvm.org.apache.hadoop.fs.Path(ruta)

    filesystem = hadoop_path.getFileSystem(
        spark._jsc.hadoopConfiguration()
    )

    return filesystem.exists(hadoop_path)


def main():
    parser = argparse.ArgumentParser(
        description="Consultas analiticas con Spark SQL - SmartCityCE"
    )

    parser.add_argument(
        "--input",
        default=INPUT_PATH,
        help="Ruta del dataset integrado en Parquet"
    )

    parser.add_argument(
        "--output-root",
        default=OUTPUT_ROOT,
        help="Directorio principal de resultados analiticos"
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Permite reemplazar resultados existentes"
    )

    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("SmartCityCE-Consultas-Analiticas")
        .master("local[2]")
        .config(
            "spark.sql.session.timeZone",
            ZONA_HORARIA_SPARK
        )
        .config(
            "spark.sql.shuffle.partitions",
            "8"
        )
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("ERROR")

        print("\n===== SMARTCITYCE - CONSULTAS ANALITICAS =====")

        print(f"\nLeyendo dataset: {args.input}")

        datos = (
            spark.read
            .parquet(args.input)
            .select(
                "timestamp",
                "building_id",
                "value",
                "temperature_c"
            )
        )

        faltantes = COLUMNAS_REQUERIDAS - set(datos.columns)

        if faltantes:
            raise ValueError(
                f"Faltan columnas requeridas: {faltantes}"
            )

        entrada = datos.count()

        if entrada == 0:
            raise ValueError("El dataset integrado esta vacio")

        edificios = datos.select(
            "building_id"
        ).distinct().count()

        print(f"Registros de entrada: {entrada}")
        print(f"Edificios encontrados: {edificios}")

        resultados = construir_consultas(
            spark,
            datos
        )

        # Verificar todas las rutas antes de comenzar
        # a escribir para evitar sobrescrituras accidentales.
        rutas = {
            nombre: f"{args.output_root.rstrip('/')}/{nombre}"
            for nombre in resultados
        }

        existentes = [
            ruta
            for ruta in rutas.values()
            if ruta_existe(spark, ruta)
        ]

        if existentes and not args.overwrite:
            raise FileExistsError(
                "Ya existen resultados analiticos. "
                "Utiliza --overwrite si deseas reemplazarlos:\n"
                + "\n".join(existentes)
            )

        modo = "overwrite" if args.overwrite else "errorifexists"

        print("\n===== RESULTADOS DE LAS CONSULTAS =====")

        for nombre, resultado in resultados.items():

            cantidad = resultado.count()

            print(f"\nConsulta: {nombre}")
            print(f"Registros generados: {cantidad}")

            resultado.show(5, truncate=False)

            destino = rutas[nombre]

            resultado.write.mode(modo).parquet(destino)

            print(f"Guardado en: {destino}")

        print("\n===== RESUMEN ANALITICO =====")
        print(f"Registros procesados: {entrada}")
        print(f"Edificios analizados: {edificios}")
        print(f"Consultas ejecutadas: {len(resultados)}")
        print(f"Directorio de salida: {args.output_root}")

        print("\nConsultas analiticas completadas correctamente.")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
