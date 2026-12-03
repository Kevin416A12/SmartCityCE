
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

from Spark.jobs.integracion_energia_clima import (
    integrar_energia_clima,
)


class TestSparkIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-Integracion")
            .master("local[2]")
            .config(
                "spark.sql.session.timeZone",
                "America/Costa_Rica"
            )
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

        cls.energia_schema = StructType([
            StructField("timestamp", TimestampType(), True),
            StructField("building_id", StringType(), True),
            StructField("value", DoubleType(), True),
            StructField("site_id", StringType(), True),
            StructField("primaryspaceusage", StringType(), True),
            StructField("sub_primaryspaceusage", StringType(), True),
            StructField("sqm", DoubleType(), True),
            StructField("timezone", StringType(), True),
        ])

        cls.clima_schema = StructType([
            StructField("timestamp", TimestampType(), True),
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

    def crear_energia(self):
        datos = [
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 00:00:00", "B002", 20.0),
            ("2016-01-01 01:00:00", "B001", 15.0),
        ]

        from datetime import datetime

        filas = [
            (
                datetime.strptime(fecha, "%Y-%m-%d %H:%M:%S"),
                edificio,
                valor,
                "Panther",
                "Office",
                "Office",
                500.0,
                "US/Eastern",
            )
            for fecha, edificio, valor in datos
        ]

        return self.spark.createDataFrame(
            filas,
            self.energia_schema,
        )

    def crear_clima(self):
        from datetime import datetime

        filas = [
            (
                datetime(2016, 1, 1, 0),
                22.0, 80, 0.0, 50, 30, 20, 60, 5.0
            ),
            (
                datetime(2016, 1, 1, 1),
                23.0, 75, 0.0, 40, 20, 10, 50, 6.0
            ),
        ]

        return self.spark.createDataFrame(
            filas,
            self.clima_schema,
        )

    def test_conserva_lecturas_coincidentes(self):
        resultado = integrar_energia_clima(
            self.crear_energia(),
            self.crear_clima(),
        )

        self.assertEqual(resultado.count(), 3)

    def test_conserva_edificios(self):
        resultado = integrar_energia_clima(
            self.crear_energia(),
            self.crear_clima(),
        )

        edificios = {
            fila["building_id"]
            for fila in resultado.select(
                "building_id"
            ).distinct().collect()
        }

        self.assertEqual(
            edificios,
            {"B001", "B002"},
        )

    def test_agrega_variables_climaticas(self):
        resultado = integrar_energia_clima(
            self.crear_energia(),
            self.crear_clima(),
        )

        self.assertEqual(len(resultado.columns), 16)
        self.assertIn("temperature_c", resultado.columns)
        self.assertIn("humidity_pct", resultado.columns)
        self.assertIn("wind_speed_kmh", resultado.columns)

    def test_asocia_clima_por_hora(self):
        resultado = integrar_energia_clima(
            self.crear_energia(),
            self.crear_clima(),
        )

        filas = resultado.select(
            "value",
            "temperature_c",
        ).collect()

        valores = {
            fila["value"]: fila["temperature_c"]
            for fila in filas
        }

        self.assertEqual(valores[10.0], 22.0)
        self.assertEqual(valores[20.0], 22.0)
        self.assertEqual(valores[15.0], 23.0)

    def test_excluye_horas_sin_clima(self):
        from datetime import datetime

        energia = self.crear_energia()

        clima = self.spark.createDataFrame(
            [
                (
                    datetime(2016, 1, 1, 0),
                    22.0, 80, 0.0, 50, 30, 20, 60, 5.0
                )
            ],
            self.clima_schema,
        )

        resultado = integrar_energia_clima(
            energia,
            clima,
        )

        self.assertEqual(resultado.count(), 2)

    def test_rechaza_horas_climaticas_duplicadas(self):
        clima = self.crear_clima()

        clima_duplicado = clima.union(
            clima.limit(1)
        )

        with self.assertRaises(ValueError):
            integrar_energia_clima(
                self.crear_energia(),
                clima_duplicado,
            )

    def test_conserva_tipo_timestamp(self):
        resultado = integrar_energia_clima(
            self.crear_energia(),
            self.crear_clima(),
        )

        self.assertIsInstance(
            resultado.schema["timestamp"].dataType,
            TimestampType,
        )


if __name__ == "__main__":
    unittest.main()
