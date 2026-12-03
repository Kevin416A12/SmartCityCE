import unittest
from datetime import datetime

from pyspark.sql import SparkSession

from Spark.jobs.consultas_analiticas import construir_consultas


class TestSparkAnalytics(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-Consultas-Analiticas")
            .master("local[2]")
            .config(
                "spark.sql.session.timeZone",
                "America/Costa_Rica"
            )
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def crear_datos(self):
        datos = [
            # Edificio B001
            (datetime(2016, 1, 1, 0), "B001", 10.0, 20.0),
            (datetime(2016, 1, 1, 1), "B001", 20.0, 22.0),
            (datetime(2016, 1, 2, 0), "B001", 30.0, 24.0),
            (datetime(2016, 2, 1, 0), "B001", 40.0, 26.0),

            # Edificio B002
            (datetime(2016, 1, 1, 0), "B002", 100.0, 20.0),
            (datetime(2016, 1, 1, 1), "B002", 200.0, 22.0),
            (datetime(2016, 1, 2, 0), "B002", 300.0, 24.0),
            (datetime(2016, 2, 1, 0), "B002", 400.0, 26.0),
        ]

        return self.spark.createDataFrame(
            datos,
            [
                "timestamp",
                "building_id",
                "value",
                "temperature_c",
            ]
        )

    def obtener_resultados(self):
        return construir_consultas(
            self.spark,
            self.crear_datos()
        )

    def test_genera_seis_consultas(self):
        resultados = self.obtener_resultados()

        esperadas = {
            "consumo_por_edificio",
            "consumo_diario",
            "consumo_mensual",
            "intervalos_consumo_elevado_p95",
            "correlacion_temperatura_por_edificio",
            "correlacion_temperatura_global",
        }

        self.assertEqual(set(resultados.keys()), esperadas)

    def test_calcula_consumo_por_edificio(self):
        resultados = self.obtener_resultados()

        filas = {
            fila["building_id"]: fila
            for fila in resultados[
                "consumo_por_edificio"
            ].collect()
        }

        self.assertEqual(len(filas), 2)

        self.assertEqual(
            filas["B001"]["cantidad_lecturas"], 4
        )
        self.assertAlmostEqual(
            filas["B001"]["valor_total"], 100.0
        )
        self.assertAlmostEqual(
            filas["B001"]["valor_promedio"], 25.0
        )

        self.assertAlmostEqual(
            filas["B002"]["valor_total"], 1000.0
        )
        self.assertAlmostEqual(
            filas["B002"]["valor_promedio"], 250.0
        )

    def test_calcula_agregaciones_diarias(self):
        resultados = self.obtener_resultados()

        diario = resultados["consumo_diario"]

        self.assertEqual(diario.count(), 6)

        fila = diario.filter(
            (diario.building_id == "B001")
            & (diario.fecha == "2016-01-01")
        ).first()

        self.assertIsNotNone(fila)
        self.assertEqual(fila["cantidad_lecturas"], 2)
        self.assertAlmostEqual(fila["valor_total"], 30.0)
        self.assertAlmostEqual(fila["valor_promedio"], 15.0)

    def test_calcula_agregaciones_mensuales(self):
        resultados = self.obtener_resultados()

        mensual = resultados["consumo_mensual"]

        self.assertEqual(mensual.count(), 4)

        fila = mensual.filter(
            (mensual.building_id == "B001")
            & (mensual.mes == "2016-01")
        ).first()

        self.assertIsNotNone(fila)
        self.assertEqual(fila["cantidad_lecturas"], 3)
        self.assertAlmostEqual(fila["valor_total"], 60.0)
        self.assertAlmostEqual(fila["valor_promedio"], 20.0)

    def test_calcula_p95_independientemente_por_edificio(self):
        resultados = self.obtener_resultados()

        p95 = resultados[
            "intervalos_consumo_elevado_p95"
        ]

        filas = p95.collect()

        self.assertEqual(len(filas), 2)

        umbrales = {
            fila["building_id"]: fila["umbral_p95"]
            for fila in filas
        }

        self.assertAlmostEqual(umbrales["B001"], 40.0)
        self.assertAlmostEqual(umbrales["B002"], 400.0)

        for fila in filas:
            self.assertGreaterEqual(
                fila["value"],
                fila["umbral_p95"]
            )

    def test_calcula_correlacion_por_edificio(self):
        resultados = self.obtener_resultados()

        correlaciones = resultados[
            "correlacion_temperatura_por_edificio"
        ]

        self.assertEqual(correlaciones.count(), 2)

        for fila in correlaciones.collect():
            self.assertAlmostEqual(
                fila["correlacion"],
                1.0,
                places=6
            )

            self.assertEqual(fila["observaciones"], 4)

    def test_calcula_correlacion_global(self):
        resultados = self.obtener_resultados()

        global_df = resultados[
            "correlacion_temperatura_global"
        ]

        self.assertEqual(global_df.count(), 1)

        fila = global_df.first()

        self.assertEqual(fila["observaciones"], 8)
        self.assertIsNotNone(fila["correlacion"])
        self.assertGreater(fila["correlacion"], 0.0)


if __name__ == "__main__":
    unittest.main()
