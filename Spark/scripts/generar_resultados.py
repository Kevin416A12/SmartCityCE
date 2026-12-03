#!/usr/bin/env python3
"""Calcula tres análisis reproducibles con Spark SQL y escribe sus CSV en HDFS.

Requiere Spark previamente instalado y HDFS con archivos de la Issue #42.
No altera datos raw/processed. Sobrescribe únicamente los 3 directorios
/smartcityce/analytics/spark/{conteo_sensores,mediciones_diarias,temperatura_diaria}.
"""
import os

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (StructType, StructField, StringType)

ROOT = os.getenv('SMARTCITYCE_HDFS_ROOT', '/smartcityce').rstrip('/')
# Ruta absoluta del NameNode; configurable si se cambia de equipo/cluster.
FS = os.getenv('SMARTCITYCE_HDFS_URI', 'hdfs://localhost:9000').rstrip('/')


def hdfs(relative):
    return f'{FS}{ROOT}/{relative}'


def export_csv(frame, folder):
    target = hdfs(f'analytics/spark/{folder}')
    frame.coalesce(1).write.mode('overwrite').option('header', True).csv(target)
    print(f'Resultado guardado en HDFS: {target}')


def main():
    spark = SparkSession.builder.appName('SmartCityCE-Analisis-HDFS').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    try:
        electrical_schema = StructType([
            StructField('timestamp', StringType(), True),
            StructField('building_id', StringType(), True),
            StructField('value', StringType(), True),
        ])
        electricity = (spark.read.option('header', True).schema(electrical_schema)
                       .csv(hdfs('processed/electricity.csv'))
                       .select(F.col('building_id').alias('sensor'),
                               F.to_timestamp('timestamp').alias('fecha'),
                               F.col('value').cast('double').alias('valor'))
                       .filter('sensor IS NOT NULL AND fecha IS NOT NULL AND valor IS NOT NULL'))
        electricity.createOrReplaceTempView('electricidad')

        by_sensor = spark.sql('''
            SELECT sensor, COUNT(*) AS mediciones
            FROM electricidad GROUP BY sensor
            ORDER BY mediciones DESC, sensor
        ''')
        export_csv(by_sensor, 'conteo_sensores')

        by_day = spark.sql('''
            SELECT CAST(fecha AS DATE) AS dia, COUNT(*) AS mediciones
            FROM electricidad GROUP BY CAST(fecha AS DATE) ORDER BY dia
        ''')
        export_csv(by_day, 'mediciones_diarias')

        weather_schema = StructType([
            StructField('timestamp', StringType(), True),
            *[StructField(name, StringType(), True) for name in (
                'temperature_c', 'humidity_pct', 'precipitation_mm',
                'cloud_cover_high_pct', 'cloud_cover_mid_pct',
                'cloud_cover_low_pct', 'cloud_cover_pct', 'wind_speed_kmh')]
        ])
        weather = (spark.read.option('header', True).schema(weather_schema)
                   .csv(hdfs('processed/weather.csv'))
                   .select(F.to_date(F.to_timestamp('timestamp')).alias('dia'),
                           F.col('temperature_c').cast('double').alias('temperatura'))
                   .filter('dia IS NOT NULL AND temperatura IS NOT NULL'))
        weather.createOrReplaceTempView('clima')
        daily_weather = spark.sql('''
            SELECT dia, AVG(temperatura) AS temperatura_media_c
            FROM clima GROUP BY dia ORDER BY dia
        ''')
        export_csv(daily_weather, 'temperatura_diaria')
        print('Listo: 3 análisis reales generados mediante Spark SQL.')
    finally:
        spark.stop()


if __name__ == '__main__':
    main()
