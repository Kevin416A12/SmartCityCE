#!/usr/bin/env bash
# Instalación de dependencias de la interfaz, sin modificar bases de datos.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ ! -f dashboard/app.py || ! -f dashboard/requirements.txt ]]; then
  echo 'ERROR: faltan dashboard/app.py o dashboard/requirements.txt.' >&2
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  command -v python3 >/dev/null || { echo 'ERROR: Python 3 no está instalado.' >&2; exit 1; }
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt -r dashboard/requirements.txt
.venv/bin/python -c 'import streamlit, psycopg2, pymongo, dotenv; print("Dependencias de dashboard verificadas")'
echo 'Instalación del dashboard terminada.'
