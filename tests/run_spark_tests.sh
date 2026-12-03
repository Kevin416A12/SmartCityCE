#!/usr/bin/env bash

set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT"

export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"

HDFS_ROOT="/smartcityce"

echo "=========================================="
echo " SMARTCITYCE - PRUEBAS HADOOP Y SPARK"
echo "=========================================="

echo ""
echo "===== VERIFICACION DEL ENTORNO ====="

for cmd in spark-submit hdfs; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "ERROR: No se encuentra el comando $cmd"
        exit 1
    fi
    echo "OK: $cmd"
done

echo ""
echo "===== VERIFICACION DE DATASETS HDFS ====="

required_paths=(
    "processed/buildings.csv"
    "processed/electricity.csv"
    "processed/weather.csv"
    "curated/energia"
    "curated/clima"
    "curated/energia_clima"
    "validation/issue48/energia"
)

analytics=(
    "consumo_por_edificio"
    "consumo_diario"
    "consumo_mensual"
    "intervalos_consumo_elevado_p95"
    "correlacion_temperatura_por_edificio"
    "correlacion_temperatura_global"
)

for path in "${required_paths[@]}"; do
    if ! hdfs dfs -test -e "$HDFS_ROOT/$path"; then
        echo "ERROR: Falta $HDFS_ROOT/$path"
        exit 1
    fi
    echo "OK: $path"
done

echo ""
echo "===== VERIFICACION DE RESULTADOS ANALITICOS ====="

for query in "${analytics[@]}"; do
    if ! hdfs dfs -test -e "$HDFS_ROOT/analytics/$query"; then
        echo "ERROR: Falta resultado analitico: $query"
        exit 1
    fi
    echo "OK: $query"
done

run_step() {
    local description="$1"
    shift

    echo ""
    echo "=========================================="
    echo " $description"
    echo "=========================================="

    if "$@"; then
        echo "RESULTADO: OK"
    else
        echo "RESULTADO: ERROR"
        echo "La ejecucion se detuvo."
        exit 1
    fi
}

run_spark_test() {
    local file="$1"

    if [[ ! -f "$file" ]]; then
        echo "ERROR: No existe $file"
        exit 1
    fi

    run_step "Prueba Spark: $file" spark-submit "$file"
}

# 1. Integridad de los seis archivos originales en HDFS.
run_step \
    "Integridad y lectura de archivos HDFS" \
    bash tests/test_hdfs.sh

# 2. Pruebas de escritura, lectura y transformaciones.
run_spark_test tests/test_spark_hdfs_io.py
run_spark_test tests/test_spark_read.py
run_spark_test tests/test_spark_energy.py
run_spark_test tests/test_spark_weather.py

# 3. Integracion y validacion de datos reales.
run_spark_test tests/test_spark_integration.py
run_spark_test tests/test_spark_data_integrity.py

# 4. Validacion del millon de registros de la Issue 48.
run_step \
    "Validacion de volumen: Issue 48" \
    spark-submit Spark/jobs/verificar_volumen.py

# 5. Validacion de las seis consultas analiticas.
run_spark_test tests/test_spark_analytics.py

echo ""
echo "=========================================="
echo " TODAS LAS PRUEBAS FINALIZARON CORRECTAMENTE"
echo "=========================================="
