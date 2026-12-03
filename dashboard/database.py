"""Conexiones de solo lectura usadas por el dashboard SmartCityCE."""
import os
from pathlib import Path
from contextlib import contextmanager
from urllib.parse import quote_plus

import psycopg2
from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')


@contextmanager
def postgres():
    """Abre una transacción PostgreSQL READ ONLY y cierra la conexión."""
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        dbname=os.getenv('DB_NAME', 'smartcityce'),
        user=os.getenv('DB_USER', 'smartcity'),
        password=os.getenv('DB_PASSWORD'),
        connect_timeout=5,
        options='-c statement_timeout=30000',
    )
    try:
        conn.set_session(readonly=True, autocommit=True)
        yield conn
    finally:
        conn.close()


@contextmanager
def mongo():
    user = os.getenv('MONGO_ROOT_USER')
    password = os.getenv('MONGO_ROOT_PASSWORD')
    if not user or password is None:
        raise RuntimeError('Faltan MONGO_ROOT_USER y/o MONGO_ROOT_PASSWORD en .env')
    host = os.getenv('MONGO_HOST', 'localhost')
    port = int(os.getenv('MONGO_PORT', '27017'))
    uri = f'mongodb://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/?authSource=admin'
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command('ping')
        yield client[os.getenv('MONGO_DATABASE', 'smartcityce')]
    finally:
        client.close()
