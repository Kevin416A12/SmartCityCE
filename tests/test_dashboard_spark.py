"""Pruebas de las diez agregaciones que se muestran en la pestaña Spark."""
import ast
import unittest
from datetime import datetime
from pathlib import Path

from pyspark.sql import SparkSession

from Spark.scripts.generar_resultados import OUTPUT_NAMES, build_outputs


class TestDashboardSpark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = (SparkSession.builder.appName('SmartCityCE-Test-Dashboard-Spark')
                     .master('local[2]')
                     .config('spark.sql.session.timeZone', 'America/Costa_Rica')
                     .config('spark.sql.shuffle.partitions', '2')
                     .getOrCreate())
        cls.spark.sparkContext.setLogLevel('ERROR')
        cls.data = cls.spark.createDataFrame([
            (datetime(2016, 1, 1), 'A', 1.0, 20.0, 'Sitio', 'Oficina'),
            (datetime(2016, 1, 1), 'B', 3.0, 20.0, 'Sitio', 'Comercio'),
            (datetime(2016, 1, 2), 'A', 2.0, 22.0, 'Sitio', 'Oficina'),
            (datetime(2016, 1, 2), 'B', 6.0, 22.0, 'Sitio', 'Comercio'),
        ], ['timestamp', 'building_id', 'value', 'temperature_c',
            'site_id', 'primaryspaceusage'])
        cls.results = build_outputs(cls.data)

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_nombres_coinciden_con_panel(self):
        panel = (Path(__file__).resolve().parents[1] / 'dashboard' / 'spark_panel.py')
        tree = ast.parse(panel.read_text(encoding='utf-8'))
        node = next(item for item in tree.body if isinstance(item, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == 'OUTPUTS'
                            for t in item.targets))
        in_panel = {v[0] for v in ast.literal_eval(node.value).values()}
        self.assertEqual(set(OUTPUT_NAMES), in_panel)
        self.assertEqual(set(self.results), in_panel)

    def test_resumen_y_ranking(self):
        summary = self.results['resumen'].first()
        self.assertEqual(summary['mediciones'], 4)
        self.assertEqual(summary['edificios'], 2)
        self.assertEqual(summary['sitios'], 1)
        rankings = {r['sensor']: r['mediciones'] for r in
                    self.results['conteo_sensores'].collect()}
        self.assertEqual(rankings, {'A': 2, 'B': 2})

    def test_temperatura_sin_multiplicar_por_edificios(self):
        daily = self.results['temperatura_diaria'].collect()
        self.assertEqual(len(daily), 2)
        self.assertEqual(sum(r['observaciones_meteorologicas'] for r in daily), 2)
        self.assertEqual({r['temperatura_media_c'] for r in daily}, {20.0, 22.0})

    def test_agrupaciones(self):
        self.assertEqual(self.results['mediciones_diarias'].count(), 2)
        monthly = self.results['tendencia_mensual'].first()
        self.assertEqual(monthly['mes'], '2016-01')
        self.assertEqual(monthly['mediciones'], 4)
        self.assertEqual(self.results['actividad_sitio'].first()['mediciones'], 4)
        self.assertEqual(self.results['categorias'].count(), 2)
        self.assertEqual(self.results['comparacion_anual'].first()['mediciones'], 4)

    def test_correlaciones_y_anomalias(self):
        for row in self.results['correlacion_edificio'].collect():
            self.assertEqual(row['mediciones'], 2)
            self.assertAlmostEqual(row['correlacion'], 1.0)
        for row in self.results['anomalias_edificio'].collect():
            self.assertEqual(row['anomalias'], 0)


if __name__ == '__main__':
    unittest.main()
