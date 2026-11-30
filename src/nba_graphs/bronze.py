"""BRONZE: CSV crudos → Parquet particionado, sin transformar valores.

Todas las columnas se leen como string para no perder información por inferencia de tipos;
el tipado se hace en silver. Se añaden columnas de linaje.
"""
from __future__ import annotations

import re
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from .config import BRONZE_DIR, CSV_DIR

_FOLDER_RE = re.compile(r"^nbastats_(po_)?(\d{4})$")


def discover_sources(csv_dir: Path = CSV_DIR, seasons: list[int] | None = None) -> list[tuple[str, int, str]]:
    """Devuelve (carpeta, season, season_type) de cada fuente extraída."""
    found = []
    for folder in sorted(p for p in csv_dir.glob("nbastats_*") if p.is_dir()):
        m = _FOLDER_RE.match(folder.name)
        if not m:
            continue
        season = int(m.group(2))
        if seasons and season not in seasons:
            continue
        found.append((str(folder), season, "playoffs" if m.group(1) else "regular"))
    return found


def read_raw(spark: SparkSession, folder: str, season: int, season_type: str) -> DataFrame:
    df = (
        spark.read.option("header", True)
        .option("inferSchema", False)
        .option("quote", '"')
        .option("escape", '"')
        .option("mode", "PERMISSIVE")
        .csv(f"{folder}/*.csv")
    )
    # Algunas exportaciones traen una columna índice sin nombre.
    for c in df.columns:
        if c in ("", "_c0") or c.lower().startswith("unnamed"):
            df = df.drop(c)
    return (
        df.withColumn("season", F.lit(season))
        .withColumn("season_type", F.lit(season_type))
        .withColumn("_source_file", F.input_file_name())
        .withColumn("_ingested_at", F.current_timestamp())
    )


def build_bronze(spark: SparkSession, seasons: list[int] | None = None, out_dir: Path = BRONZE_DIR) -> int:
    sources = discover_sources(seasons=seasons)
    if not sources:
        raise FileNotFoundError(f"No hay CSV en {CSV_DIR}. Ejecuta primero scripts/download_data.py")
    total = 0
    path = str(out_dir / "pbp")
    for folder, season, season_type in sources:
        df = read_raw(spark, folder, season, season_type)
        # partitionOverwriteMode=dynamic: solo se reescribe la partición de esta temporada.
        df.write.mode("overwrite").partitionBy("season_type", "season").parquet(path)
        n = (
            spark.read.parquet(path)
            .where((F.col("season") == season) & (F.col("season_type") == season_type))
            .count()
        )
        total += n
        print(f"bronze {season_type:8s} {season}: {n:,} eventos")
    return total
