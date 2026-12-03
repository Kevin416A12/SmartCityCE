
import unittest

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
    IntegerType,
    TimestampType,
)

from Spark.jobs.etl_clima import transformar_clima


class TestSparkWeather(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-ETL-Clima")
            .master("local[2]")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

        cls.schema = StructType([
            StructField("timestamp", StringType(), True),
            StructField("temperature_c", DoubleType(), True),
            StructField("humidity_pct", IntegerType(), True),
            StructField("precipitation_mm", DoubleType(), True),
            StructField("cloud_cover_high_pct", IntegerType(), True),
            StructField("cloud_cover_mid_pct", IntegerType(), True),
            StructField("cloud_cover_low_pct", IntegerType(), True),
            StructField("cloud_cover_pct", IntegerType(), True),
            StructField("wind_speed_kmh", DoubleType(), True),
        ])

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def crear_datos(self, filas):
        return self.spark.createDataFrame(
            filas,
            self.schema,
        )

    def fila(self, timestamp="2016-01-01 00:00:00",
             temperatura=22.5, humedad=80,
             precipitacion=0.0, viento=5.0):
        return (
            timestamp,
            temperatura,
            humedad,
            precipitacion,
            50,
            30,
            20,
            60,
            viento,
        )

    def test_conserva_registros_validos(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 01:00:00"),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 2)

    def test_elimina_fechas_invalidas(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("fecha_invalida"),
            self.fila(None),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 1)

    def test_elimina_valores_nulos(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 01:00:00",
                      temperatura=None),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 1)

    def test_elimina_nan_e_infinitos(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 01:00:00",
                      temperatura=float("nan")),
            self.fila("2016-01-01 02:00:00",
                      viento=float("inf")),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 1)

    def test_valida_porcentajes(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 01:00:00",
                      humedad=120),
            self.fila("2016-01-01 02:00:00",
                      humedad=-5),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 1)

    def test_elimina_precipitacion_y_viento_negativos(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 01:00:00",
                      precipitacion=-2.0),
            self.fila("2016-01-01 02:00:00",
                      viento=-3.0),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 1)

    def test_elimina_duplicados_identicos(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 00:00:00"),
            self.fila("2016-01-01 01:00:00"),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 2)

    def test_descarta_duplicados_conflictivos(self):
        datos = self.crear_datos([
            self.fila("2016-01-01 00:00:00",
                      temperatura=20.0),
            self.fila("2016-01-01 00:00:00",
                      temperatura=30.0),
            self.fila("2016-01-01 01:00:00",
                      temperatura=25.0),
        ])

        resultado = transformar_clima(datos)

        self.assertEqual(resultado.count(), 1)
        self.assertEqual(
            resultado.first()["temperature_c"],
            25.0,
        )

    def test_normaliza_timestamp(self):
        datos = self.crear_datos([
            self.fila()
        ])

        resultado = transformar_clima(datos)

        self.assertIsInstance(
            resultado.schema["timestamp"].dataType,
            TimestampType,
        )


if __name__ == "__main__":
    unittest.main()

