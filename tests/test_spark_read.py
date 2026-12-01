import unittest

from pyspark.sql import SparkSession
from pyspark.sql.functions import col
from pyspark.sql.types import (
    TimestampType,
    DoubleType,
    IntegerType
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from Spark.jobs.lectura_tipado import (
    HDFS_ROOT,
    BUILDINGS_SCHEMA,
    ELECTRICITY_SCHEMA,
    WEATHER_SCHEMA,
    read_csv
)


class TestSparkRead(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .appName("SmartCityCE-Test-Lectura")
            .master("local[*]")
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

        cls.buildings = read_csv(
            cls.spark,
            f"{HDFS_ROOT}/buildings.csv",
            BUILDINGS_SCHEMA
        )

        cls.electricity = read_csv(
            cls.spark,
            f"{HDFS_ROOT}/electricity.csv",
            ELECTRICITY_SCHEMA
        ).withColumn(
            "timestamp",
            col("timestamp").cast(TimestampType())
        )

        cls.weather = read_csv(
            cls.spark,
            f"{HDFS_ROOT}/weather.csv",
            WEATHER_SCHEMA
        ).withColumn(
            "timestamp",
            col("timestamp").cast(TimestampType())
        )

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()


    def test_row_counts(self):
        self.assertEqual(self.buildings.count(), 136)
        self.assertEqual(self.electricity.count(), 1817156)
        self.assertEqual(self.weather.count(), 17544)

    def test_column_counts(self):
        self.assertEqual(len(self.buildings.columns), 7)
        self.assertEqual(len(self.electricity.columns), 3)
        self.assertEqual(len(self.weather.columns), 9)

    def test_timestamp_types(self):
        self.assertIsInstance(
            self.electricity.schema["timestamp"].dataType,
            TimestampType
        )
        self.assertIsInstance(
            self.weather.schema["timestamp"].dataType,
            TimestampType
        )

    def test_numeric_types(self):
        self.assertIsInstance(
            self.electricity.schema["value"].dataType,
            DoubleType
        )
        self.assertIsInstance(
            self.weather.schema["humidity_pct"].dataType,
            IntegerType
        )
        self.assertIsInstance(
            self.weather.schema["temperature_c"].dataType,
            DoubleType
        )

    def test_timestamp_values(self):
        self.assertEqual(
            self.electricity.filter(col("timestamp").isNull()).count(),
            0
        )

        self.assertEqual(
            self.weather.filter(col("timestamp").isNull()).count(),
            0
        )

    

if __name__ == "__main__":
    unittest.main()