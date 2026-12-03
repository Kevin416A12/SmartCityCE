"""Consultas limitadas para la interfaz; ninguna modifica las bases."""
import pandas as pd
from psycopg2.extras import RealDictCursor
from database import postgres, mongo


def _sql(query, params=()):
    with postgres() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, params)
            return pd.DataFrame([dict(row) for row in cursor.fetchall()])


def pg_counts():
    df = _sql('''
        SELECT
          (SELECT COUNT(*) FROM edificio) AS edificios,
          (SELECT COUNT(*) FROM sensor) AS sensores,
          (SELECT COUNT(*) FROM lectura_sql) AS lecturas,
          (SELECT COUNT(*) FROM registro_meteorologico) AS clima
    ''')
    return df.iloc[0].to_dict()


def pg_sensors():
    return _sql('''SELECT s.id_sensor, s.nombre, s.estado, c.nombre_categoria AS categoria,
                         e.id_edificio, u.nombre_zona
                  FROM sensor s
                  JOIN categoria_sensor c ON s.id_categoria = c.id_categoria
                  LEFT JOIN edificio e ON s.id_edificio = e.id_edificio
                  LEFT JOIN ubicacion u ON e.id_ubicacion = u.id_ubicacion
                  ORDER BY s.nombre LIMIT 2000''')


def pg_sensor_readings(sensor_id, limit=100):
    return _sql('''SELECT fecha_hora, valor, unidad
                  FROM lectura_sql WHERE id_sensor = %s
                  ORDER BY fecha_hora DESC LIMIT %s''', (int(sensor_id), int(limit)))


def pg_sensor_daily(sensor_id, days=30):
    return _sql('''WITH ultima AS (
                    SELECT MAX(fecha_hora)::date AS fecha FROM lectura_sql WHERE id_sensor = %s
                  )
                  SELECT l.fecha_hora::date AS dia, AVG(l.valor)::float8 AS promedio,
                         COUNT(*) AS lecturas
                  FROM lectura_sql l CROSS JOIN ultima u
                  WHERE l.id_sensor = %s AND l.fecha_hora >= (u.fecha - %s::int + 1)
                  GROUP BY l.fecha_hora::date ORDER BY dia''', (int(sensor_id), int(sensor_id), int(days)))


def pg_weather(days=30):
    return _sql('''WITH ultima AS (SELECT MAX(fecha_hora)::date AS fecha
                                FROM registro_meteorologico)
                  SELECT fecha_hora::date AS dia, AVG(temperatura)::float8 AS temperatura_media_c
                  FROM registro_meteorologico, ultima
                  WHERE fecha_hora >= (ultima.fecha - %s::int + 1)
                  GROUP BY fecha_hora::date ORDER BY dia''', (int(days),))


def mongo_count():
    with mongo() as db:
        return db['lecturas'].count_documents({})


def mongo_sensors():
    with mongo() as db:
        return sorted(str(x) for x in db['lecturas'].distinct('id_sensor') if x is not None)


def mongo_readings(sensor, limit=100):
    with mongo() as db:
        docs = list(db['lecturas'].find(
            {'id_sensor': sensor},
            {'_id': 0, 'id_sensor': 1, 'fecha_hora': 1, 'medicion.valor': 1,
             'medicion.unidad': 1, 'ubicacion.zona': 1}
        ).sort('fecha_hora', -1).limit(int(limit)))
    rows = []
    for d in docs:
        rows.append({'fecha_hora_utc': d.get('fecha_hora'),
                     'valor': d.get('medicion', {}).get('valor'),
                     'unidad': d.get('medicion', {}).get('unidad'),
                     'zona': d.get('ubicacion', {}).get('zona')})
    return pd.DataFrame(rows)


def mongo_sensor_stats(sensor):
    with mongo() as db:
        agg = list(db['lecturas'].aggregate([
            {'$match': {'id_sensor': sensor}},
            {'$group': {'_id': None, 'cantidad': {'$sum': 1},
                        'promedio': {'$avg': '$medicion.valor'},
                        'minimo': {'$min': '$medicion.valor'},
                        'maximo': {'$max': '$medicion.valor'}}},
        ], maxTimeMS=30000))
    return agg[0] if agg else None
