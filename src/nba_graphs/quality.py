"""Reporte de calidad de datos por temporada y tipo de temporada.

Mide la veracidad del play-by-play en cada etapa (bronze → silver) y la conciliación
interna de puntos contra el marcador final. Opcionalmente concilia contra un box score externo.
"""
from __future__ import annotations

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from .config import BRONZE_DIR, GOLD_DIR, REPORTS_DIR, SILVER_DIR

KEYS = ["season_type", "season"]


def _rate(flag: str) -> F.Column:
    return F.avg(F.col(flag).cast("double"))


def quality_report(spark: SparkSession, seasons: list[int] | None = None) -> DataFrame:
    bronze = spark.read.parquet(str(BRONZE_DIR / "pbp"))
    events = spark.read.parquet(str(SILVER_DIR / "events"))
    made = spark.read.parquet(str(SILVER_DIR / "made_shots"))
    tg = spark.read.parquet(str(SILVER_DIR / "team_game"))
    if seasons:
        bronze, events, made, tg = (d.where(F.col("season").isin(seasons)) for d in (bronze, events, made, tg))

    b = bronze.groupBy(*KEYS).agg(F.count("*").alias("bronze_rows"))
    e = events.groupBy(*KEYS).agg(
        F.count("*").alias("silver_events"),
        F.countDistinct("game_id").alias("games"),
    )
    m = made.groupBy(*KEYS).agg(
        F.count("*").alias("made_fg"),
        _rate("is_assisted").alias("assisted_fg_share"),
        _rate("qa_missing_team").alias("missing_team_rate"),
        _rate("qa_cross_team_assist").alias("cross_team_assist_rate"),
        _rate("qa_assist_text_mismatch").alias("assist_text_mismatch_rate"),
    )
    g = tg.groupBy(*KEYS).agg(
        _rate("qa_score_match").alias("score_match_rate"),
        (1 - _rate("qa_two_teams")).alias("games_not_two_teams_rate"),
    )
    return (
        b.join(e, KEYS, "left").join(m, KEYS, "left").join(g, KEYS, "left")
        .withColumn("duplicate_rows", F.col("bronze_rows") - F.col("silver_events"))
        .withColumn("events_per_game", F.col("silver_events") / F.col("games"))
        .orderBy(*KEYS)
    )


def reconcile_with_boxscore(spark: SparkSession, boxscore: DataFrame) -> DataFrame:
    """Concilia asistencias reconstruidas vs. box score oficial.

    `boxscore` debe tener: game_id (string de 10 dígitos), team_id (long), ast (int).
    Fuente sugerida: tabla `game` de Kaggle wyattowalsh/basketball (columnas ast_home/ast_away).
    """
    made = spark.read.parquet(str(SILVER_DIR / "made_shots"))
    rebuilt = made.groupBy("season", "season_type", "game_id", "team_id").agg(
        F.sum(F.col("is_assisted").cast("int")).alias("ast_rebuilt")
    )
    return (
        rebuilt.join(boxscore.select("game_id", "team_id", F.col("ast").alias("ast_official")), ["game_id", "team_id"])
        .withColumn("ast_diff", F.col("ast_rebuilt") - F.col("ast_official"))
        .groupBy("season_type", "season")
        .agg(
            F.count("*").alias("team_games"),
            F.avg((F.col("ast_diff") == 0).cast("double")).alias("exact_match_rate"),
            F.avg(F.abs("ast_diff")).alias("mean_abs_diff"),
        )
        .orderBy("season_type", "season")
    )


def write_quality_report(spark: SparkSession, seasons: list[int] | None = None,
                         gold_dir: Path = GOLD_DIR, reports_dir: Path = REPORTS_DIR) -> DataFrame:
    rep = quality_report(spark, seasons)
    rep.write.mode("overwrite").parquet(str(gold_dir / "quality_report"))
    reports_dir.mkdir(parents=True, exist_ok=True)
    pdf = spark.read.parquet(str(gold_dir / "quality_report")).orderBy(*KEYS).toPandas()
    pdf.to_csv(reports_dir / "quality_report.csv", index=False)
    print("reporte de calidad:", reports_dir / "quality_report.csv")
    return rep
