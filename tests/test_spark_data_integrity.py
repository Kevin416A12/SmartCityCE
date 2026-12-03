import unittest

from pyspark.sql import SparkSession
from pyspark.sql.functions import col
from pyspark.sql.types import (
    TimestampType,
    DoubleType,
    IntegerType,
)

from Spark.jobs.integracion_energia_clima import (
    ENERGIA_PATH,
    CLIMA_PATH,
    OUTPUT_PATH,
)


class TestSparkDataIntegrity(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-Integridad-Real")
            .master("local[2]")
            .config(
                "spark.sql.session.timeZone",
                "America/Costa_Rica"
            )
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

        # Leer los tres datasets reales desde HDFS.
        cls.energia = cls.spark.read.parquet(ENERGIA_PATH)
        cls.clima = cls.spark.read.parquet(CLIMA_PATH)
        cls.integrado = cls.spark.read.parquet(OUTPUT_PATH)

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_datasets_disponibles_y_no_vacios(self):
        self.assertGreater(self.energia.count(), 0)
        self.assertGreater(self.clima.count(), 0)
        self.assertGreater(self.integrado.count(), 0)

    def test_esquema_integrado(self):

        columnas_esperadas = [
            "timestamp",
            "building_id",
            "value",
            "site_id",
            "primaryspaceusage",
            "sub_primaryspaceusage",
            "sqm",
            "timezone",
            "temperature_c",
            "humidity_pct",
            "precipitation_mm",
            "cloud_cover_high_pct",
            "cloud_cover_mid_pct",
            "cloud_cover_low_pct",
            "cloud_cover_pct",
            "wind_speed_kmh",
        ]

        self.assertEqual(
            self.integrado.columns,
            columnas_esperadas
        )

        self.assertIsInstance(
            self.integrado.schema["timestamp"].dataType,
            TimestampType
        )

        self.assertIsInstance(
            self.integrado.schema["value"].dataType,
            DoubleType
        )

        self.assertIsInstance(
            self.integrado.schema["temperature_c"].dataType,
            DoubleType
        )

        self.assertIsInstance(
            self.integrado.schema["humidity_pct"].dataType,
            IntegerType
        )

    def test_timestamps_meteorologicos_son_unicos(self):

        duplicados = (
            self.clima
            .groupBy("timestamp")
            .count()
            .filter(col("count") > 1)
            .limit(1)
            .count()
        )

        self.assertEqual(
            duplicados,
            0,
            "Existen timestamps meteorologicos duplicados."
        )

    def test_integracion_conserva_cardinalidad_del_join(self):

        # Calcular independientemente cuantas lecturas
        # deberian sobrevivir al INNER JOIN por timestamp.
        esperados = (
            self.energia
            .join(
                self.clima.select("timestamp"),
                on="timestamp",
                how="inner"
            )
            .count()
        )

        obtenidos = self.integrado.count()

        self.assertEqual(
            obtenidos,
            esperados,
            "La cantidad de registros integrados no coincide "
            "con el INNER JOIN esperado."
        )

        self.assertLessEqual(
            obtenidos,
            self.energia.count()
        )

    def test_no_se_multiplican_lecturas_por_edificio_y_hora(self):

        duplicados = (
            self.integrado
            .groupBy("building_id", "timestamp")
            .count()
            .filter(col("count") > 1)
            .limit(1)
            .count()
        )

        self.assertEqual(
            duplicados,
            0,
            "La integracion multiplico lecturas energeticas."
        )

    def test_no_existen_campos_criticos_nulos(self):

        columnas_criticas = [
            "timestamp",
            "building_id",
            "value",
            "temperature_c",
            "humidity_pct",
            "precipitation_mm",
            "wind_speed_kmh",
        ]

        condicion = None

        for nombre in columnas_criticas:
            actual = col(nombre).isNull()

            condicion = (
                actual
                if condicion is None
                else condicion | actual
            )

        registros_invalidos = (
            self.integrado
            .filter(condicion)
            .limit(1)
            .count()
        )

        self.assertEqual(
            registros_invalidos,
            0,
            "Existen registros con campos criticos nulos."
        )

    def test_mediciones_integradas_pertenecen_a_las_fuentes(self):

        # Comprobar que las mediciones energeticas
        # integradas existen en el dataset energetico.
        columnas_energia = [
            "timestamp",
            "building_id",
            "value",
        ]

        energia_integrada = self.integrado.select(
            *columnas_energia
        )

        energia_original = self.energia.select(
            *columnas_energia
        )

        energia_sin_origen = (
            energia_integrada
            .join(
                energia_original,
                on=columnas_energia,
                how="left_anti"
            )
            .limit(1)
            .count()
        )

        self.assertEqual(
            energia_sin_origen,
            0,
            "Existen mediciones integradas que no pertenecen "
            "al dataset energetico."
        )

        # Comprobar que las variables meteorologicas
        # integradas corresponden al dataset de clima.
        columnas_clima = [
            "timestamp",
            "temperature_c",
            "humidity_pct",
            "precipitation_mm",
            "cloud_cover_high_pct",
            "cloud_cover_mid_pct",
            "cloud_cover_low_pct",
            "cloud_cover_pct",
            "wind_speed_kmh",
        ]

        clima_integrado = self.integrado.select(
            *columnas_clima
        )

        clima_original = self.clima.select(
            *columnas_clima
        )

        clima_sin_origen = (
            clima_integrado
            .join(
                clima_original,
                on=columnas_clima,
                how="left_anti"
            )
            .limit(1)
            .count()
        )

        self.assertEqual(
            clima_sin_origen,
            0,
            "Existen variables climaticas que no corresponden "
            "al dataset meteorologico original."
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
