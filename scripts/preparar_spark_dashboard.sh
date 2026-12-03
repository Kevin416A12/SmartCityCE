#!/usr/bin/env bash
# Generación explícita de análisis (no se ejecuta al encender Streamlit).
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export HADOOP_HOME="${HADOOP_HOME:-$HOME/hadoop}"
export HADOOP_CONF_DIR="${HADOOP_CONF_DIR:-$HADOOP_HOME/etc/hadoop}"
export JAVA_HOME="${HADOOP_JAVA_HOME:-${JAVA_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}}"
export SPARK_HOME="${SPARK_HOME:-$HOME/spark}"
export PATH="$JAVA_HOME/bin:$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$SPARK_HOME/bin:$PATH"
command -v hdfs >/dev/null || { echo 'ERROR: hdfs no disponible.' >&2; exit 1; }
command -v spark-submit >/dev/null || { echo 'ERROR: spark-submit no disponible. Configura SPARK_HOME.' >&2; exit 1; }
hdfs dfs -test -e /smartcityce/curated/energia_clima || {
  echo 'ERROR: falta /smartcityce/curated/energia_clima. Ejecuta primero los ETL Spark de tus compañeros.' >&2
  exit 1
}
if [[ "${1:-}" == '--overwrite' ]]; then
  spark-submit --master 'local[2]' Spark/scripts/generar_resultados.py --overwrite
elif [[ $# == 0 ]]; then
  spark-submit --master 'local[2]' Spark/scripts/generar_resultados.py
else
  echo 'Uso: bash scripts/preparar_spark_dashboard.sh [--overwrite]' >&2
  exit 2
fi
printf '\nOK: resultados calculados. Abre Spark en http://localhost:8501 y pulsa Actualizar datos.\n'
