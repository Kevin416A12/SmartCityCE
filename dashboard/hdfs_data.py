"""Lecturas HDFS acotadas y de solo lectura para Streamlit.

No crea, elimina ni modifica archivos HDFS. Los paths son constantes del proyecto.
"""
from io import StringIO
import os
import re
import subprocess

import pandas as pd

HDFS_ROOT = os.getenv('SMARTCITYCE_HDFS_ROOT', '/smartcityce').rstrip('/')
DATA_FILES = {
    'BDG2 - metadatos originales': 'raw/bdg2/metadata.csv',
    'BDG2 - electricidad original': 'raw/bdg2/electricity_cleaned.csv',
    'Open-Meteo original': 'raw/open_meteo/orlando_weather_2016_2017.csv',
    'Edificios procesados': 'processed/buildings.csv',
    'Electricidad procesada': 'processed/electricity.csv',
    'Clima procesado': 'processed/weather.csv',
}
SPARK_RESULTS = {
    'Mediciones por sensor': ('conteo_sensores', 'sensor', 'mediciones'),
    'Mediciones por día': ('mediciones_diarias', 'dia', 'mediciones'),
    'Temperatura media diaria': ('temperatura_diaria', 'dia', 'temperatura_media_c'),
}


def _run(*args, timeout=25):
    try:
        p = subprocess.run(['hdfs', 'dfs', *args], capture_output=True,
                           text=True, timeout=timeout, check=False)
    except FileNotFoundError as error:
        raise RuntimeError('No se encuentra el comando hdfs en PATH. Inicia con scripts/start_all.sh.') from error
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('La consulta a HDFS excedió el tiempo de espera.') from error
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[:500] or 'Error de HDFS')
    return p.stdout


def _path(relative):
    return f'{HDFS_ROOT}/{relative}'


def hdfs_size():
    raw = _run('-du', '-s', _path(''), timeout=25).strip()
    parts = raw.split()
    if len(parts) < 3:
        raise RuntimeError(f'Salida de HDFS inesperada: {raw!r}')
    return int(parts[0]), int(parts[1])


def hdfs_files():
    rows = []
    for label, relative in DATA_FILES.items():
        path = _path(relative)
        try:
            bytes_count = int(_run('-stat', '%b', path).strip())
            rows.append({'archivo': label, 'ruta_hdfs': path, 'bytes': bytes_count,
                         'MiB': round(bytes_count / 1024**2, 2), 'estado': 'Disponible'})
        except RuntimeError:
            rows.append({'archivo': label, 'ruta_hdfs': path, 'bytes': None,
                         'MiB': None, 'estado': 'No disponible'})
    return pd.DataFrame(rows)


def hdfs_preview(file_label, max_lines=12):
    """Solo se previsualizan archivos procesados; nunca se lee el CSV eléctrico completo."""
    relative = DATA_FILES[file_label]
    if not relative.startswith('processed/'):
        raise ValueError('Solo se permite previsualizar CSV procesados.')
    # hdfs dfs -head entrega solo una parte acotada del archivo.
    raw = _run('-head', _path(relative), timeout=20)
    lines = raw.splitlines()
    if not lines:
        return pd.DataFrame()
    # Descartar última línea potencialmente truncada por -head.
    if not raw.endswith('\n') and len(lines) > 1:
        lines.pop()
    return pd.read_csv(StringIO('\n'.join(lines[:max_lines + 1])))


def spark_result(result_name, max_bytes=2_000_000):
    """Lee una salida CSV pequeña generada realmente por Spark en HDFS."""
    directory, _x, _y = SPARK_RESULTS[result_name]
    folder = _path(f'analytics/spark/{directory}')
    try:
        output = _run('-ls', folder)
    except RuntimeError as error:
        if 'No such file' in str(error) or 'File does not exist' in str(error):
            return None
        raise
    files = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 8:
            path = parts[-1]
            if re.search(r'/part-[^/]+\.csv$', path):
                files.append((int(parts[4]), path))
    if not files:
        return None
    if sum(size for size, _ in files) > max_bytes:
        raise RuntimeError('El resultado excede 2 MB. Reduce/agrega la salida en Spark.')
    chunks = [_run('-cat', path, timeout=35) for _, path in sorted(files)]
    return pd.concat([pd.read_csv(StringIO(part)) for part in chunks], ignore_index=True)
