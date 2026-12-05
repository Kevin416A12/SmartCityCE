#!/usr/bin/env python3
"""Prepara las diez tablas agregadas que consume el dashboard Spark.

Fuente: Parquet de energia-clima ya integrado por el ETL oficial.
Destino: exclusivamente /smartcityce/analytics/spark/{nombre} (CSV acotados).
No cambia tablas SQL/Mongo ni los datasets raw, processed, curated o los
resultados Parquet de Spark/jobs/consultas_analiticas.py.
"""

import argparse
import os

from pyspark.sql import SparkSession, functions as F

HDFS_ROOT = os.getenv('SMARTCITYCE_HDFS_ROOT', '/smartcityce').rstrip('/')
HDFS_URI = os.getenv('SMARTCITYCE_HDFS_URI', 'hdfs://localhost:9000').rstrip('/')
INPUT_DEFAULT = f'{HDFS_URI}{HDFS_ROOT}/curated/energia_clima'
OUTPUT_DEFAULT = f'{HDFS_URI}{HDFS_ROOT}/analytics/spark'
TIMEZONE = 'America/Costa_Rica'

OUTPUT_NAMES = (
    'resumen', 'conteo_sensores', 'mediciones_diarias', 'temperatura_diaria',
    'tendencia_mensual', 'actividad_sitio', 'categorias',
    'comparacion_anual', 'correlacion_edificio', 'anomalias_edificio',
)
REQUIRED_COLUMNS = {
    'timestamp', 'building_id', 'value', 'temperature_c',
    'site_id', 'primaryspaceusage',
}


def build_outputs(data):
    """Devuelve DataFrames pequeños; todas las métricas provienen de datos reales."""
    fecha = F.to_date('timestamp')
    mes = F.date_format('timestamp', 'yyyy-MM')
    anio = F.year('timestamp')

    # El mismo registro de clima aparece en varios edificios: usar cada hora
    # meteorológica una sola vez al calcular su temperatura media diaria.
    clima_unico = data.select('timestamp', 'temperature_c').dropDuplicates(['timestamp'])

    estadisticas = data.groupBy('building_id').agg(
        F.avg('value').alias('_media'),
        F.stddev_pop('value').alias('_desviacion'),
    )
    comparacion = data.join(F.broadcast(estadisticas), on='building_id', how='inner')
    es_atipico = F.when(
        (F.col('_desviacion') > 0)
        & (F.abs((F.col('value') - F.col('_media')) / F.col('_desviacion')) > 3),
        F.lit(1),
    ).otherwise(F.lit(0))

    return {
        'resumen': data.agg(
            F.count('*').alias('mediciones'),
            F.countDistinct('building_id').alias('edificios'),
            F.countDistinct('site_id').alias('sitios'),
            F.min('timestamp').alias('primera_fecha'),
            F.max('timestamp').alias('ultima_fecha'),
        ),
        'conteo_sensores': data.groupBy('building_id').agg(
            F.count('*').alias('mediciones')
        ).withColumnRenamed('building_id', 'sensor'),
        'mediciones_diarias': data.groupBy(fecha.alias('dia')).agg(
            F.count('*').alias('mediciones')
        ),
        'temperatura_diaria': clima_unico.groupBy(fecha.alias('dia')).agg(
            F.avg('temperature_c').alias('temperatura_media_c'),
            F.count('*').alias('observaciones_meteorologicas'),
        ),
        'tendencia_mensual': data.groupBy(mes.alias('mes')).agg(
            F.avg('value').alias('valor_medio'),
            F.count('*').alias('mediciones'),
        ),
        'actividad_sitio': data.groupBy(
            F.coalesce(F.col('site_id'), F.lit('(sin sitio)')).alias('site_id')
        ).agg(F.count('*').alias('mediciones')),
        'categorias': data.groupBy(
            F.coalesce(F.col('primaryspaceusage'), F.lit('(sin categoria)'))
            .alias('primaryspaceusage')
        ).agg(F.count('*').alias('mediciones')),
        'comparacion_anual': data.groupBy(anio.alias('anio')).agg(
            F.count('*').alias('mediciones')
        ),
        'correlacion_edificio': data.groupBy('building_id').agg(
            F.count('*').alias('mediciones'),
            F.corr('value', 'temperature_c').alias('correlacion'),
        ),
        'anomalias_edificio': comparacion.groupBy('building_id').agg(
            F.sum(es_atipico).cast('long').alias('anomalias')
        ),
    }


def hdfs_exists(spark, uri):
    path = spark._jvm.org.apache.hadoop.fs.Path(uri)
    filesystem = path.getFileSystem(spark._jsc.hadoopConfiguration())
    return filesystem.exists(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generar resúmenes Spark para SmartCityCE')
    parser.add_argument('--input', default=INPUT_DEFAULT, help='Parquet integrado en HDFS')
    parser.add_argument('--output-root', default=OUTPUT_DEFAULT,
                        help='Directorio para tablas CSV agregadas en HDFS')
    parser.add_argument('--overwrite', action='store_true',
                        help='Reemplazar exclusivamente las diez tablas del dashboard')
    args = parser.parse_args(argv)

    spark = (SparkSession.builder.appName('SmartCityCE-Spark-Dashboard')
             .master('local[2]')
             .config('spark.sql.session.timeZone', TIMEZONE)
             .config('spark.sql.shuffle.partitions', '8')
             .getOrCreate())
    spark.sparkContext.setLogLevel('ERROR')
    data = None
    try:
        if not hdfs_exists(spark, args.input):
            raise FileNotFoundError(f'No existe el dataset integrado: {args.input}')
        source = spark.read.parquet(args.input)
        missing = REQUIRED_COLUMNS - set(source.columns)
        if missing:
            raise ValueError(f'Faltan columnas del Parquet integrado: {sorted(missing)}')
        data = source.select(*sorted(REQUIRED_COLUMNS)).cache()
        count = data.count()
        if not count:
            raise ValueError('El dataset integrado está vacío')
        print(f'Lecturas integradas: {count:,}')

        outputs = build_outputs(data)
        targets = {name: f"{args.output_root.rstrip('/')}/{name}" for name in OUTPUT_NAMES}
        existing = [path for path in targets.values() if hdfs_exists(spark, path)]
        if existing and not args.overwrite:
            raise FileExistsError('Ya existen tablas de dashboard; para regenerarlas usa '
                                  '--overwrite. Rutas:\n' + '\n'.join(existing))

        mode = 'overwrite' if args.overwrite else 'errorifexists'
        for name in OUTPUT_NAMES:
            # Resultados resumidos y pequeños. Nunca se exportan las lecturas
            # individuales ni los ~92 mil intervalos P95 completos.
            frame = outputs[name]
            count_rows = frame.count()
            frame.coalesce(1).write.mode(mode).option('header', True).csv(targets[name])
            print(f'{name}: {count_rows:,} filas -> {targets[name]}')
        print('OK: diez tablas analíticas listas para la pestaña Spark.')
    finally:
        if data is not None:
            data.unpersist()
        spark.stop()


if __name__ == '__main__':
    main()
