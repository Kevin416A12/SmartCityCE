import unittest
import uuid

from datetime import datetime

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType,
    StructField,
    TimestampType,
    StringType,
    DoubleType,
)


class TestSparkHdfsIO(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-HDFS-IO")
            .master("local[2]")
            .config(
                "spark.sql.session.timeZone",
                "America/Costa_Rica"
            )
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

        cls.hadoop_conf = (
            cls.spark.sparkContext
            ._jsc.hadoopConfiguration()
        )

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_escritura_y_lectura_parquet_hdfs(self):

        identificador = uuid.uuid4().hex

        output_path = (
            "hdfs://localhost:9000/"
            "smartcityce/validation/issue51/hdfs_io/"
            + identificador
        )

        schema = StructType([
            StructField("timestamp", TimestampType(), True),
            StructField("building_id", StringType(), True),
            StructField("value", DoubleType(), True),
        ])

        datos = [
            (datetime(2016, 1, 1, 0, 0), "B001", 10.0),
            (datetime(2016, 1, 1, 1, 0), "B001", 20.0),
            (datetime(2016, 1, 1, 0, 0), "B002", 35.5),
            (datetime(2016, 1, 2, 0, 0), "B002", 40.0),
        ]

        original = self.spark.createDataFrame(
            datos,
            schema
        )

        hadoop_path = (
            self.spark._jvm.org.apache.hadoop.fs.Path(
                output_path
            )
        )

        filesystem = hadoop_path.getFileSystem(
            self.hadoop_conf
        )

        try:
            # Escritura en HDFS.
            original.write.mode("errorifexists").parquet(
                output_path
            )

            self.assertTrue(
                filesystem.exists(hadoop_path),
                "No se creó el directorio Parquet en HDFS."
            )

            # Verificación del marcador de escritura.
            success_path = (
                self.spark._jvm.org.apache.hadoop.fs.Path(
                    output_path + "/_SUCCESS"
                )
            )

            self.assertTrue(
                filesystem.exists(success_path),
                "No se encontró el archivo _SUCCESS."
            )

            # Lectura independiente desde HDFS.
            recuperado = self.spark.read.parquet(
                output_path
            )

            self.assertEqual(
                recuperado.columns,
                ["timestamp", "building_id", "value"]
            )

            self.assertEqual(
                recuperado.count(),
                len(datos)
            )

            # Comparación de los registros.
            esperados = sorted(
                datos,
                key=lambda x: (x[1], x[0])
            )

            obtenidos = sorted(
                [
                    (
                        fila["timestamp"],
                        fila["building_id"],
                        float(fila["value"])
                    )
                    for fila in recuperado.collect()
                ],
                key=lambda x: (x[1], x[0])
            )

            self.assertEqual(
                obtenidos,
                esperados,
                "Los registros recuperados son diferentes."
            )

        finally:
            # Eliminación de los archivos temporales.
            if filesystem.exists(hadoop_path):
                filesystem.delete(hadoop_path, True)

        self.assertFalse(
            filesystem.exists(hadoop_path),
            "No se eliminaron los archivos temporales."
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
