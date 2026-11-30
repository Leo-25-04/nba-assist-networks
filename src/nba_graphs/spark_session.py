"""Construcción de la SparkSession con parámetros razonables para local o Colab."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from pyspark.sql import SparkSession


def get_spark(app_name: str = "nba-assist-networks", shuffle_partitions: int | None = None) -> SparkSession:
    # En Windows los workers de Python deben usar el mismo intérprete que el driver.
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    # Los workers de Python (applyInPandas) deben poder importar nba_graphs.
    src_dir = str(Path(__file__).resolve().parents[1])
    paths = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    if src_dir not in paths:
        os.environ["PYTHONPATH"] = os.pathsep.join([src_dir, *paths])
    cores = os.cpu_count() or 4
    builder = (
        SparkSession.builder.appName(app_name)
        .master(os.environ.get("SPARK_MASTER", f"local[{cores}]"))
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "4g"))
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions or cores * 2))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.execution.arrow.pyspark.enabled", "true")
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
    )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
