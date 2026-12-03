"""Consultas de solo lectura acotadas para SmartCityCE.

Todas las series se filtran por sensor y rango de fechas; no se carga el histórico
completo en memoria. Los filtros son parámetros SQL/Mongo y no cadenas SQL.
"""
from datetime import datetime, time, timedelta, timezone

import pandas as pd
from psycopg2.extras import RealDictCursor

from database import mongo, postgres


def _sql(query, params=()):
    with postgres() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, params)
            return pd.DataFrame([dict(row) for row in cursor.fetchall()])


def _window(start, end):
    """Intervalo semiabierto [inicio 00:00, día posterior a fin 00:00)."""
    if start > end:
        raise ValueError('La fecha inicial debe ser anterior o igual a la fecha final.')
    return datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)


def pg_counts():
    data = _sql('''
        SELECT (SELECT COUNT(*) FROM edificio) AS edificios,
               (SELECT COUNT(*) FROM sensor) AS sensores,
               (SELECT COUNT(*) FROM lectura_sql) AS lecturas,
               (SELECT COUNT(*) FROM registro_meteorologico) AS clima
    ''')
    return data.iloc[0].to_dict()


def pg_sensors():
    return _sql('''
        SELECT s.id_sensor, s.nombre, s.estado,
               c.nombre_categoria AS categoria, e.id_edificio,
               u.nombre_zona
        FROM sensor s
        JOIN categoria_sensor c ON s.id_categoria = c.id_categoria
        LEFT JOIN edificio e ON e.id_edificio = s.id_edificio
        LEFT JOIN ubicacion u ON u.id_ubicacion = e.id_ubicacion
        ORDER BY s.nombre LIMIT 2000
    ''')


def pg_bounds(sensor_id):
    frame = _sql('''
        SELECT MIN(fecha_hora)::date AS inicio, MAX(fecha_hora)::date AS fin
        FROM lectura_sql WHERE id_sensor = %s
    ''', (int(sensor_id),))
    return (frame.iloc[0]['inicio'], frame.iloc[0]['fin']) if not frame.empty else (None, None)


def pg_sensor_series(sensor_id, start, end):
    lo, hi = _window(start, end)
    return _sql('''
        SELECT fecha_hora::date AS dia, AVG(valor)::float8 AS promedio,
               MIN(valor)::float8 AS minimo, MAX(valor)::float8 AS maximo,
               COUNT(*)::bigint AS mediciones
        FROM lectura_sql
        WHERE id_sensor = %s AND fecha_hora >= %s AND fecha_hora < %s
        GROUP BY fecha_hora::date ORDER BY dia
    ''', (int(sensor_id), lo, hi))


def pg_sensor_readings(sensor_id, start, end, limit=150):
    lo, hi = _window(start, end)
    return _sql('''
        SELECT fecha_hora, valor::float8 AS valor, unidad
        FROM lectura_sql
        WHERE id_sensor = %s AND fecha_hora >= %s AND fecha_hora < %s
        ORDER BY fecha_hora DESC LIMIT %s
    ''', (int(sensor_id), lo, hi, min(int(limit), 500)))


def pg_weather_bounds():
    df = _sql('''SELECT MIN(fecha_hora)::date AS inicio,
                       MAX(fecha_hora)::date AS fin FROM registro_meteorologico''')
    return (df.iloc[0]['inicio'], df.iloc[0]['fin']) if not df.empty else (None, None)


def pg_weather_series(start, end):
    lo, hi = _window(start, end)
    return _sql('''
        SELECT fecha_hora::date AS dia,
               AVG(temperatura)::float8 AS temperatura_media_c,
               AVG(humedad_relativa)::float8 AS humedad_media_pct,
               SUM(precipitacion)::float8 AS precipitacion_total
        FROM registro_meteorologico
        WHERE fecha_hora >= %s AND fecha_hora < %s
        GROUP BY fecha_hora::date ORDER BY dia
    ''', (lo, hi))


def pg_temperature_readings(start, end, limit=150):
    # Mediciones reales Open-Meteo, no sensores IoT ficticios.
    lo, hi = _window(start, end)
    return _sql('''
        SELECT r.fecha_hora,
               r.temperatura::float8 AS temperatura_c,
               r.humedad_relativa::float8 AS humedad_pct,
               r.precipitacion::float8 AS precipitacion,
               u.nombre_zona AS zona
        FROM registro_meteorologico r
        LEFT JOIN ubicacion u ON r.id_ubicacion = u.id_ubicacion
        WHERE r.fecha_hora >= %s AND r.fecha_hora < %s
          AND r.temperatura IS NOT NULL
        ORDER BY r.fecha_hora DESC
        LIMIT %s
    ''', (lo, hi, min(int(limit), 500)))


def pg_locations():
    return _sql('''
        SELECT u.id_ubicacion, u.nombre_zona, u.distrito,
               u.latitud::float8 AS lat, u.longitud::float8 AS lon,
               COUNT(e.id_edificio)::bigint AS edificios
        FROM ubicacion u LEFT JOIN edificio e ON e.id_ubicacion = u.id_ubicacion
        WHERE u.latitud BETWEEN -90 AND 90
          AND u.longitud BETWEEN -180 AND 180
        GROUP BY u.id_ubicacion, u.nombre_zona, u.distrito,
                 u.latitud, u.longitud
        ORDER BY edificios DESC
    ''')


def mongo_count():
    with mongo() as db:
        return db['lecturas'].count_documents({})


def mongo_sensors():
    with mongo() as db:
        return sorted(str(x) for x in db['lecturas'].distinct('id_sensor') if x is not None)


def mongo_bounds(sensor):
    with mongo() as db:
        coll = db['lecturas']
        lo = coll.find_one({'id_sensor': sensor}, {'fecha_hora': 1, '_id': 0},
                           sort=[('fecha_hora', 1)])
        hi = coll.find_one({'id_sensor': sensor}, {'fecha_hora': 1, '_id': 0},
                           sort=[('fecha_hora', -1)])
    return ((lo or {}).get('fecha_hora'), (hi or {}).get('fecha_hora'))


def _mongo_match(sensor, start, end):
    lo, hi = _window(start, end)
    # BSON dates in this project are stored as instants in UTC.
    return {'id_sensor': sensor, 'fecha_hora': {
        '$gte': lo.replace(tzinfo=timezone.utc), '$lt': hi.replace(tzinfo=timezone.utc)}}


def mongo_series(sensor, start, end):
    with mongo() as db:
        docs = list(db['lecturas'].aggregate([
            {'$match': _mongo_match(sensor, start, end)},
            {'$match': {'medicion.valor': {'$type': 'number'}}},
            {'$group': {
                '_id': {'$dateToString': {'format': '%Y-%m-%d', 'date': '$fecha_hora', 'timezone': 'UTC'}},
                'mediciones': {'$sum': 1}, 'promedio': {'$avg': '$medicion.valor'},
                'minimo': {'$min': '$medicion.valor'}, 'maximo': {'$max': '$medicion.valor'}}},
            {'$sort': {'_id': 1}},
        ], maxTimeMS=30000, allowDiskUse=True))
    return pd.DataFrame([{'dia': d['_id'], 'mediciones': d['mediciones'],
                          'promedio': d['promedio'], 'minimo': d['minimo'],
                          'maximo': d['maximo']} for d in docs])


def mongo_readings(sensor, start, end, limit=150):
    with mongo() as db:
        docs = list(db['lecturas'].find(
            _mongo_match(sensor, start, end),
            {'_id': 0, 'fecha_hora': 1, 'medicion.valor': 1,
             'medicion.unidad': 1, 'ubicacion.zona': 1}
        ).sort('fecha_hora', -1).limit(min(int(limit), 500)))
    return pd.DataFrame([{
        'fecha_hora_utc': d.get('fecha_hora'),
        'valor': (d.get('medicion') or {}).get('valor'),
        'unidad': (d.get('medicion') or {}).get('unidad'),
        'zona': (d.get('ubicacion') or {}).get('zona'),
    } for d in docs])


def mongo_zones_for_sensor(sensor, start, end):
    with mongo() as db:
        rows = list(db['lecturas'].aggregate([
            {'$match': _mongo_match(sensor, start, end)},
            {'$group': {'_id': '$ubicacion.zona', 'mediciones': {'$sum': 1}}},
            {'$sort': {'mediciones': -1}}, {'$limit': 30}
        ], maxTimeMS=30000, allowDiskUse=True))
    return pd.DataFrame([{'zona': x['_id'] or '(sin zona)',
                          'mediciones': x['mediciones']} for x in rows])
