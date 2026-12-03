#!/usr/bin/env bash
# SmartCityCE: arranca servicios existentes + dashboard, SIN inicializar ni cargar datos.
# Ctrl+C detiene Streamlit; PostgreSQL, MongoDB y HDFS permanecen en marcha.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

fail() { echo "ERROR: $*" >&2; exit 1; }
info() { printf '\n==> %s\n' "$*"; }

[[ -f .env ]] || fail 'Falta .env. Créalo con cp .env.example .env y coloca tus credenciales reales.'
[[ -x .venv/bin/python ]] || fail 'Falta .venv; ejecuta bash scripts/install_dashboard.sh'
[[ -f dashboard/app.py ]] || fail 'Falta dashboard/app.py.'
command -v pg_isready >/dev/null 2>&1 || fail 'Falta pg_isready (PostgreSQL client).'
command -v docker >/dev/null 2>&1 || fail 'Falta Docker.'
docker compose version >/dev/null 2>&1 || fail 'Falta Docker Compose.'

# Las variables .env se cargan en Python, no se imprimen ni se pasan como argumentos de comandos.
info 'Iniciando PostgreSQL si está detenido'
if ! pg_isready -h localhost -p 5432 -q; then
  command -v systemctl >/dev/null 2>&1 || fail 'Este script requiere systemctl en Ubuntu.'
  sudo systemctl start postgresql
fi

info 'Iniciando Docker si es necesario'
if ! docker info >/dev/null 2>&1; then
  sudo systemctl start docker
fi
docker info >/dev/null 2>&1 || fail 'Docker no responde. Revisa permisos del usuario y el servicio.'

info 'Iniciando MongoDB existente'
docker compose up -d mongodb

info 'Verificando PostgreSQL y MongoDB con las credenciales de .env'
.venv/bin/python - <<'PY'
import os, sys, time
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv
import psycopg2
from pymongo import MongoClient

load_dotenv(Path.cwd() / '.env')
try:
    with psycopg2.connect(host=os.getenv('DB_HOST','localhost'),port=os.getenv('DB_PORT','5432'),
                          dbname=os.getenv('DB_NAME','smartcityce'),user=os.getenv('DB_USER','smartcity'),
                          password=os.getenv('DB_PASSWORD'),connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT 1')
            assert cur.fetchone()[0] == 1
    print('OK: PostgreSQL conectado')
except Exception as exc:
    sys.exit(f'ERROR: PostgreSQL no conecta con .env: {exc}')

user=os.getenv('MONGO_ROOT_USER')
password=os.getenv('MONGO_ROOT_PASSWORD')
if not user or password is None:
    sys.exit('ERROR: faltan MONGO_ROOT_USER/MONGO_ROOT_PASSWORD en .env')
port=os.getenv('MONGO_PORT','27017')
host=os.getenv('MONGO_HOST','localhost')
uri=f'mongodb://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/?authSource=admin'
last_error=None
for attempt in range(20):
    try:
        with MongoClient(uri,serverSelectionTimeoutMS=1500,connectTimeoutMS=1500) as client:
            client.admin.command('ping')
        print('OK: MongoDB conectado')
        break
    except Exception as exc:
        last_error=exc
        time.sleep(1)
else:
    sys.exit(f'ERROR: MongoDB no conecta con .env: {last_error}')
PY

info 'Comprobando HDFS'
export HADOOP_HOME="${HADOOP_HOME:-$HOME/hadoop}"
export HADOOP_CONF_DIR="$HADOOP_HOME/etc/hadoop"
export JAVA_HOME="${HADOOP_JAVA_HOME:-/usr/lib/jvm/java-11-openjdk-amd64}"
export PATH="$JAVA_HOME/bin:$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$PATH"
command -v hdfs >/dev/null 2>&1 || fail 'No se encuentra hdfs. Comprueba HADOOP_HOME.'
if ! hdfs dfs -ls / >/dev/null 2>&1; then
  info 'HDFS detenido: iniciando con el script existente'
  bash Hadoop/scripts/start_hadoop.sh
fi
hdfs dfs -ls / >/dev/null 2>&1 || fail 'HDFS no responde después de iniciar Hadoop.'
echo 'OK: HDFS disponible'

info 'Iniciando dashboard en http://localhost:8501'
exec .venv/bin/python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501
