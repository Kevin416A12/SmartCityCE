
import argparse
import json
import math
import os
import platform
import statistics
import sys
import time

from datetime import datetime, timezone
from pathlib import Path

from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    avg,
    col,
    count,
    date_format,
    isnan,
    sum as spark_sum,
    to_timestamp,
    trim,
)
from pyspark.sql.types import StringType

from Spark.jobs.lectura_tipado import ELECTRICITY_SCHEMA


CSV_PATH = (
    "hdfs://localhost:9000/"
    "smartcityce/processed/electricity.csv"
)

PARQUET_PATH = (
    "hdfs://localhost:9000/"
    "smartcityce/curated/energia"
)

DEFAULT_OUTPUT = "Spark/results/issue50_benchmark.json"


def load_dataset(spark, source, path):
    """Carga el dataset CSV o Parquet."""

    if source == "csv":
        return (
            spark.read
            .option("header", True)
            .schema(ELECTRICITY_SCHEMA)
            .csv(path)
        )

    return spark.read.parquet(path)


def normalize_dataset(df):
    """Selecciona y normaliza las columnas comunes."""

    if isinstance(df.schema["timestamp"].dataType, StringType):
        df = df.withColumn(
            "timestamp",
            to_timestamp(
                col("timestamp"),
                "yyyy-MM-dd HH:mm:ss"
            )
        )

    df = df.withColumn(
        "building_id",
        trim(col("building_id"))
    )

    return (
        df.select(
            "timestamp",
            "building_id",
            "value"
        )
        .filter(
            col("timestamp").isNotNull()
            & col("building_id").isNotNull()
            & (col("building_id") != "")
            & col("value").isNotNull()
            & (~isnan(col("value")))
            & (col("value") >= 0)
            & (col("value") != float("inf"))
        )
    )


def consulta_mensual(df):
    """Agregación mensual común para todos los experimentos."""

    return (
        df.groupBy(
            "building_id",
            date_format(
                col("timestamp"),
                "yyyy-MM"
            ).alias("mes")
        )
        .agg(
            count("*").alias("lecturas"),
            spark_sum("value").alias("valor_total"),
            avg("value").alias("valor_promedio")
        )
    )


def obtener_resumen(rows):
    """Resume los resultados de una agregación."""

    return {
        "grupos": len(rows),
        "registros": sum(
            int(row["lecturas"]) for row in rows
        )
    }


def benchmark_sin_cache(
    spark,
    nombre,
    source,
    path,
    shuffle,
    warmups,
    runs
):
    """Mide lectura y agregación sin utilizar caché."""

    spark.conf.set(
        "spark.sql.shuffle.partitions",
        str(shuffle)
    )

    warmup_times = []
    measured_times = []

    expected_summary = None
    input_partitions = None

    print(f"\n===== {nombre} =====")

    for iteration in range(warmups + runs):

        spark.catalog.clearCache()

        start = time.perf_counter()

        raw = load_dataset(spark, source, path)
        df = normalize_dataset(raw)

        if input_partitions is None:
            input_partitions = df.rdd.getNumPartitions()

        rows = consulta_mensual(df).collect()

        elapsed = time.perf_counter() - start

        summary = obtener_resumen(rows)

        if expected_summary is None:
            expected_summary = summary
        elif summary != expected_summary:
            raise RuntimeError(
                f"Resultados inconsistentes en {nombre}"
            )

        if iteration < warmups:
            warmup_times.append(elapsed)
            print(
                f"Calentamiento {iteration + 1}: "
                f"{elapsed:.3f} s"
            )
        else:
            measured_times.append(elapsed)
            print(
                f"Medicion {len(measured_times)}: "
                f"{elapsed:.3f} s"
            )

    return {
        "source": source,
        "shuffle_partitions": shuffle,
        "cache": False,
        "input_partitions": input_partitions,
        "output_groups": expected_summary["grupos"],
        "valid_rows": expected_summary["registros"],
        "warmup_seconds": warmup_times,
        "runs_seconds": measured_times,
        "median_seconds": statistics.median(measured_times),
        "min_seconds": min(measured_times),
        "max_seconds": max(measured_times)
    }


def benchmark_con_cache(
    spark,
    path,
    shuffle,
    warmups,
    runs
):
    """Mide el costo de cargar la caché y las consultas posteriores."""

    print("\n===== PARQUET CON CACHE =====")

    spark.catalog.clearCache()

    spark.conf.set(
        "spark.sql.shuffle.partitions",
        str(shuffle)
    )

    start_cache = time.perf_counter()

    cached = normalize_dataset(
        load_dataset(spark, "parquet", path)
    ).persist(StorageLevel.MEMORY_AND_DISK)

    valid_rows = cached.count()

    cache_seconds = (
        time.perf_counter() - start_cache
    )

    input_partitions = cached.rdd.getNumPartitions()

    print(
        f"Tiempo de materializacion de cache: "
        f"{cache_seconds:.3f} s"
    )

    print(f"Registros almacenados en cache: {valid_rows}")

    warmup_times = []
    measured_times = []

    expected_summary = None

    try:
        for iteration in range(warmups + runs):

            start = time.perf_counter()

            rows = consulta_mensual(cached).collect()

            elapsed = time.perf_counter() - start

            summary = obtener_resumen(rows)

            if expected_summary is None:
                expected_summary = summary
            elif summary != expected_summary:
                raise RuntimeError(
                    "Resultados inconsistentes con cache"
                )

            if iteration < warmups:
                warmup_times.append(elapsed)
                print(
                    f"Calentamiento {iteration + 1}: "
                    f"{elapsed:.3f} s"
                )
            else:
                measured_times.append(elapsed)
                print(
                    f"Medicion {len(measured_times)}: "
                    f"{elapsed:.3f} s"
                )

    finally:
        cached.unpersist(blocking=True)

    return {
        "source": "parquet",
        "shuffle_partitions": shuffle,
        "cache": True,
        "cache_storage_level": "MEMORY_AND_DISK",
        "cache_materialization_seconds": cache_seconds,
        "input_partitions": input_partitions,
        "output_groups": expected_summary["grupos"],
        "valid_rows": valid_rows,
        "warmup_seconds": warmup_times,
        "runs_seconds": measured_times,
        "median_seconds": statistics.median(measured_times),
        "min_seconds": min(measured_times),
        "max_seconds": max(measured_times)
    }


def collect_aggregates(spark, source, path):
    """Obtiene resultados completos para validar equivalencia."""

    df = normalize_dataset(
        load_dataset(spark, source, path)
    )

    rows = consulta_mensual(df).collect()

    return {
        (row["building_id"], row["mes"]): (
            int(row["lecturas"]),
            float(row["valor_total"]),
            float(row["valor_promedio"])
        )
        for row in rows
    }


def validar_equivalencia(spark, csv_path, parquet_path):
    """Compara los resultados CSV y Parquet."""

    print("\n===== VALIDACION DE EQUIVALENCIA =====")

    csv_results = collect_aggregates(
        spark, "csv", csv_path
    )

    parquet_results = collect_aggregates(
        spark, "parquet", parquet_path
    )

    csv_keys = set(csv_results)
    parquet_keys = set(parquet_results)

    mismatches = []

    for key in csv_keys & parquet_keys:

        csv_value = csv_results[key]
        parquet_value = parquet_results[key]

        same_count = csv_value[0] == parquet_value[0]

        same_sum = math.isclose(
            csv_value[1],
            parquet_value[1],
            rel_tol=1e-9,
            abs_tol=1e-5
        )

        same_avg = math.isclose(
            csv_value[2],
            parquet_value[2],
            rel_tol=1e-9,
            abs_tol=1e-7
        )

        if not (same_count and same_sum and same_avg):
            mismatches.append(str(key))

    equivalent = (
        csv_keys == parquet_keys
        and len(mismatches) == 0
    )

    result = {
        "equivalent": equivalent,
        "csv_groups": len(csv_results),
        "parquet_groups": len(parquet_results),
        "different_keys": len(csv_keys ^ parquet_keys),
        "mismatched_groups": len(mismatches),
        "examples": mismatches[:5]
    }

    print(f"Grupos CSV: {len(csv_results)}")
    print(f"Grupos Parquet: {len(parquet_results)}")
    print(f"Grupos diferentes: {result['different_keys']}")
    print(f"Grupos con diferencias: {len(mismatches)}")
    print(f"Resultados equivalentes: {equivalent}")

    return result


def mejora_porcentual(base, optimizado):
    if base <= 0:
        return None

    return round(
        ((base - optimizado) / base) * 100,
        2
    )


def obtener_memoria_total_gb():
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")

        return round(
            pages * page_size / (1024 ** 3),
            2
        )
    except (ValueError, OSError, AttributeError):
        return None


def main():

    parser = argparse.ArgumentParser(
        description="Benchmark de rendimiento SmartCityCE"
    )

    parser.add_argument(
        "--csv-path",
        default=CSV_PATH
    )

    parser.add_argument(
        "--parquet-path",
        default=PARQUET_PATH
    )

    parser.add_argument(
        "--runs",
        type=int,
        default=3
    )

    parser.add_argument(
        "--warmups",
        type=int,
        default=1
    )

    parser.add_argument(
        "--baseline-shuffle",
        type=int,
        default=200
    )

    parser.add_argument(
        "--optimized-shuffle",
        type=int,
        default=8
    )

    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT
    )

    args = parser.parse_args()

    if args.runs < 1 or args.warmups < 0:
        parser.error("runs debe ser >= 1 y warmups >= 0")

    if args.baseline_shuffle < 1 or args.optimized_shuffle < 1:
        parser.error("Las particiones deben ser mayores que cero")

    spark = (
        SparkSession.builder
        .appName("SmartCityCE-Benchmark-Issue50")
        .master("local[2]")
        .config("spark.sql.shuffle.partitions", str(args.baseline_shuffle))
        .config("spark.sql.adaptive.enabled", "false")
        .getOrCreate()
    )

    try:
        spark.sparkContext.setLogLevel("ERROR")

        print("\n====================================")
        print(" SMARTCITYCE - BENCHMARK ISSUE #50")
        print("====================================")

        print(f"Spark: {spark.version}")
        print(f"Master: {spark.sparkContext.master}")
        print(f"CPU disponibles: {os.cpu_count()}")
        print(f"RAM total: {obtener_memoria_total_gb()} GB")
        print(
            "Adaptive Query Execution: "
            f"{spark.conf.get('spark.sql.adaptive.enabled')}"
        )

        print(f"\nCSV: {args.csv_path}")
        print(f"Parquet: {args.parquet_path}")
        print(f"Calentamientos: {args.warmups}")
        print(f"Mediciones: {args.runs}")

        scenarios = {}

        scenarios["csv_shuffle_200"] = benchmark_sin_cache(
            spark,
            "A - CSV, sin cache",
            "csv",
            args.csv_path,
            args.baseline_shuffle,
            args.warmups,
            args.runs
        )

        scenarios["parquet_shuffle_200"] = benchmark_sin_cache(
            spark,
            "B - Parquet, sin cache",
            "parquet",
            args.parquet_path,
            args.baseline_shuffle,
            args.warmups,
            args.runs
        )

        scenarios["parquet_shuffle_8"] = benchmark_sin_cache(
            spark,
            "C - Parquet, shuffle optimizado",
            "parquet",
            args.parquet_path,
            args.optimized_shuffle,
            args.warmups,
            args.runs
        )

        scenarios["parquet_shuffle_8_cached"] = benchmark_con_cache(
            spark,
            args.parquet_path,
            args.optimized_shuffle,
            args.warmups,
            args.runs
        )

        validation = validar_equivalencia(
            spark,
            args.csv_path,
            args.parquet_path
        )

        csv_median = scenarios[
            "csv_shuffle_200"
        ]["median_seconds"]

        parquet_median = scenarios[
            "parquet_shuffle_200"
        ]["median_seconds"]

        optimized_median = scenarios[
            "parquet_shuffle_8"
        ]["median_seconds"]

        cached_median = scenarios[
            "parquet_shuffle_8_cached"
        ]["median_seconds"]

        cache_cost = scenarios[
            "parquet_shuffle_8_cached"
        ]["cache_materialization_seconds"]

        saving_per_query = optimized_median - cached_median

        if saving_per_query > 0:
            break_even = math.ceil(
                cache_cost / saving_per_query
            )
        else:
            break_even = None

        comparison = {
            "parquet_vs_csv_improvement_pct": mejora_porcentual(
                csv_median,
                parquet_median
            ),
            "shuffle_optimized_improvement_pct": mejora_porcentual(
                parquet_median,
                optimized_median
            ),
            "cache_query_improvement_pct": mejora_porcentual(
                optimized_median,
                cached_median
            ),
            "cache_break_even_queries": break_even
        }

        result = {
            "issue": 50,
            "generated_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),

            "environment": {
                "spark_version": spark.version,
                "master": spark.sparkContext.master,
                "cpu_count": os.cpu_count(),
                "memory_total_gb": obtener_memoria_total_gb(),
                "platform": platform.platform(),
                "adaptive_execution": False,
                "session_timezone": spark.conf.get(
                    "spark.sql.session.timeZone"
                )
            },

            "configuration": {
                "baseline_shuffle": args.baseline_shuffle,
                "optimized_shuffle": args.optimized_shuffle,
                "warmups": args.warmups,
                "runs": args.runs
            },

            "sources": {
                "csv": args.csv_path,
                "parquet": args.parquet_path
            },

            "validation": validation,
            "scenarios": scenarios,
            "comparison": comparison
        }

        output = Path(args.output)
        output.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with output.open(
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                result,
                file,
                indent=4,
                ensure_ascii=False
            )

        print("\n====================================")
        print(" RESUMEN DE RENDIMIENTO")
        print("====================================")

        for name, scenario in scenarios.items():
            print(
                f"{name}: "
                f"{scenario['median_seconds']:.3f} s "
                f"(mediana)"
            )

        print("\nMejoras porcentuales:")

        for name, value in comparison.items():
            print(f"{name}: {value}")

        print(f"\nEquivalencia: {validation['equivalent']}")
        print(f"Resultados JSON: {output}")

        if not validation["equivalent"]:
            print(
                "\nADVERTENCIA: los datasets no produjeron "
                "resultados equivalentes."
            )

        print("\nBenchmark finalizado.")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
