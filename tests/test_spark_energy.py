
import unittest

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
)

from Spark.jobs.etl_energia import transformar_energia


class TestSparkEnergy(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-ETL-Energia")
            .master("local[2]")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

        cls.electricity_schema = StructType([
            StructField("timestamp", StringType(), True),
            StructField("building_id", StringType(), True),
            StructField("value", DoubleType(), True),
        ])

        cls.buildings_schema = StructType([
            StructField("building_id", StringType(), True),
            StructField("site_id", StringType(), True),
            StructField("primaryspaceusage", StringType(), True),
            StructField("sub_primaryspaceusage", StringType(), True),
            StructField("sqm", DoubleType(), True),
            StructField("timezone", StringType(), True),
            StructField("electricity", StringType(), True),
        ])

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def crear_edificios(self):
        datos = [
            ("B001", "Panther", "Office", "Office",
             500.0, "US/Eastern", "Yes"),
            ("B002", "Panther", "Education", "Research",
             300.0, "US/Eastern", "Yes"),
            ("B003", "Panther", "Office", "Office",
             200.0, "US/Eastern", "No"),
        ]

        return self.spark.createDataFrame(
            datos, self.buildings_schema
        )

    def crear_lecturas(self):
        datos = [
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 01:00:00", "B001", 15.0),
            ("2016-01-01 00:00:00", "B002", 20.0),
        ]

        return self.spark.createDataFrame(
            datos, self.electricity_schema
        )

    def test_conserva_lecturas_validas(self):
        resultado = transformar_energia(
            self.crear_lecturas(),
            self.crear_edificios(),
        )

        self.assertEqual(resultado.count(), 3)

    def test_elimina_valores_invalidos(self):
        datos = [
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 01:00:00", "B001", None),
            ("2016-01-01 02:00:00", "B001", -5.0),
            ("2016-01-01 03:00:00", "B001", float("nan")),
        ]

        lecturas = self.spark.createDataFrame(
            datos, self.electricity_schema
        )

        resultado = transformar_energia(
            lecturas, self.crear_edificios()
        )

        self.assertEqual(resultado.count(), 1)

    def test_elimina_duplicados(self):
        datos = [
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 01:00:00", "B001", 15.0),
        ]

        lecturas = self.spark.createDataFrame(
            datos, self.electricity_schema
        )

        resultado = transformar_energia(
            lecturas, self.crear_edificios()
        )

        self.assertEqual(resultado.count(), 2)

    def test_excluye_edificios_sin_electricidad(self):
        datos = [
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 00:00:00", "B003", 20.0),
        ]

        lecturas = self.spark.createDataFrame(
            datos, self.electricity_schema
        )

        resultado = transformar_energia(
            lecturas, self.crear_edificios()
        )

        self.assertEqual(resultado.count(), 1)

    def test_agrega_metadatos(self):
        resultado = transformar_energia(
            self.crear_lecturas(),
            self.crear_edificios(),
        )

        self.assertIn("site_id", resultado.columns)
        self.assertIn("primaryspaceusage", resultado.columns)
        self.assertIn("sqm", resultado.columns)
        self.assertIn("timezone", resultado.columns)

    def test_normaliza_fechas(self):
        from pyspark.sql.types import TimestampType

        resultado = transformar_energia(
            self.crear_lecturas(),
            self.crear_edificios(),
        )

        self.assertIsInstance(
            resultado.schema["timestamp"].dataType,
            TimestampType
        )

    def test_descarta_duplicados_conflictivos(self):
        datos = [
            ("2016-01-01 00:00:00", "B001", 10.0),
            ("2016-01-01 00:00:00", "B001", 20.0),
            ("2016-01-01 01:00:00", "B001", 15.0),
        ]

        lecturas = self.spark.createDataFrame(
            datos, self.electricity_schema
        )

        resultado = transformar_energia(
            lecturas, self.crear_edificios()
        )

        self.assertEqual(resultado.count(), 1)
        self.assertEqual(resultado.first()["value"], 15.0)


if __name__ == "__main__":
    unittest.main()

