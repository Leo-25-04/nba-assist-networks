"""SILVER: eventos tipados y deduplicados + tablas derivadas con flags de calidad.

Tablas:
  events      un registro por (game_id, eventnum)
  made_shots  canastas convertidas con anotador, asistente validado y puntos
  team_game   puntos reconstruidos por equipo-partido, rival, resultado y conciliación con SCORE
"""
from __future__ import annotations

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from .config import BRONZE_DIR, EVT_FREE_THROW, EVT_MADE_FG, SILVER_DIR

_ID_COLS = ["PLAYER1_ID", "PLAYER1_TEAM_ID", "PLAYER2_ID", "PLAYER2_TEAM_ID", "PLAYER3_ID", "PLAYER3_TEAM_ID"]


def _to_long(c: str):
    # Algunos exportadores escriben "1610612744.0"; double → long cubre ambos casos.
    return F.col(c).cast("double").cast("long")


def clean_events(bronze: DataFrame) -> DataFrame:
    """Tipado, normalización de GAME_ID y deduplicación por (game_id, eventnum)."""
    df = bronze.select(
        F.lpad(_to_long("GAME_ID").cast("string"), 10, "0").alias("game_id"),
        "season",
        "season_type",
        F.col("EVENTNUM").cast("int").alias("eventnum"),
        F.col("EVENTMSGTYPE").cast("int").alias("event_type"),
        F.col("EVENTMSGACTIONTYPE").cast("int").alias("event_action"),
        F.col("PERIOD").cast("int").alias("period"),
        F.col("PCTIMESTRING").alias("clock"),
        F.col("HOMEDESCRIPTION").alias("home_desc"),
        F.col("VISITORDESCRIPTION").alias("visitor_desc"),
        F.col("NEUTRALDESCRIPTION").alias("neutral_desc"),
        F.col("SCORE").alias("score"),
        *[_to_long(c).alias(c.lower()) for c in _ID_COLS],
        F.col("PLAYER1_NAME").alias("player1_name"),
        F.col("PLAYER2_NAME").alias("player2_name"),
        F.col("PLAYER1_TEAM_ABBREVIATION").alias("player1_team_abbr"),
    ).withColumn(
        "description",
        F.upper(F.concat_ws(" | ", "home_desc", "visitor_desc", "neutral_desc")),
    )
    w = Window.partitionBy("game_id", "eventnum").orderBy(F.col("description").desc_nulls_last())
    return df.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")


def made_shots(events: DataFrame) -> DataFrame:
    """Canastas convertidas con asistente validado.

    Asistencia válida: PLAYER2_ID > 0, mismo equipo que el anotador y distinto jugador.
    Las canastas con asistente inválido se conservan como NO asistidas y quedan marcadas.
    """
    fg = events.where(F.col("event_type") == EVT_MADE_FG)
    p2_present = F.coalesce(F.col("player2_id"), F.lit(0)) > 0
    same_team = F.coalesce(F.col("player2_team_id") == F.col("player1_team_id"), F.lit(False))
    valid_ast = p2_present & same_team & (F.col("player2_id") != F.col("player1_id"))
    text_ast = F.col("description").contains(" AST)")
    return fg.select(
        "game_id",
        "season",
        "season_type",
        "eventnum",
        "period",
        F.col("player1_team_id").alias("team_id"),
        F.col("player1_team_abbr").alias("team_abbr"),
        F.col("player1_id").alias("scorer_id"),
        F.col("player1_name").alias("scorer_name"),
        F.when(valid_ast, F.col("player2_id")).alias("assister_id"),
        F.when(valid_ast, F.col("player2_name")).alias("assister_name"),
        F.when(F.col("description").contains("3PT"), 3).otherwise(2).alias("points"),
        valid_ast.alias("is_assisted"),
        # Flags de calidad
        F.col("player1_team_id").isNull().alias("qa_missing_team"),
        (p2_present & ~same_team).alias("qa_cross_team_assist"),
        (p2_present != text_ast).alias("qa_assist_text_mismatch"),
    )


def _final_scores(events: DataFrame) -> DataFrame:
    """Marcador final oficial ("A - B") como par (bajo, alto).

    No se usa "el último SCORE": en algunos partidos los eventos vienen desordenados entre
    periodos (p. ej. 0049600063). Como el marcador nunca baja, el final es el SCORE con
    mayor total de puntos, independiente del orden.
    """
    parts = F.split(F.regexp_replace("score", r"\s", ""), "-")
    a, b = parts[0].cast("int"), parts[1].cast("int")
    return (
        events.where(F.col("score").isNotNull())
        .select("game_id", "score", F.least(a, b).alias("low"), F.greatest(a, b).alias("high"))
        .where(F.col("low").isNotNull() & F.col("high").isNotNull())
        .groupBy("game_id")
        .agg(F.max_by(F.struct("score", "low", "high"), F.col("low") + F.col("high")).alias("f"))
        .select(
            "game_id",
            F.col("f.score").alias("final_score"),
            F.col("f.low").alias("final_low"),
            F.col("f.high").alias("final_high"),
        )
    )


def team_game(events: DataFrame) -> DataFrame:
    """Una fila por equipo-partido con puntos reconstruidos, rival, victoria y flag de conciliación."""
    is_fg = F.col("event_type") == EVT_MADE_FG
    # Un TL convertido siempre trae "(N PTS)". No basta con "no dice MISS": en los datos reales
    # hay TL con descripción incompleta ("Free Throw 2 of 2") que no sumaron puntos.
    is_ft_made = (F.col("event_type") == EVT_FREE_THROW) & F.col("description").contains(" PTS)")
    pts = F.when(is_fg & F.col("description").contains("3PT"), 3).when(is_fg, 2).when(is_ft_made, 1).otherwise(0)

    per_team = (
        events.where((is_fg | is_ft_made) & F.col("player1_team_id").isNotNull())
        .groupBy("game_id", "season", "season_type", F.col("player1_team_id").alias("team_id"))
        .agg(F.sum(pts).alias("pts"), F.first("player1_team_abbr", ignorenulls=True).alias("team_abbr"))
    )
    n_teams = per_team.groupBy("game_id").agg(F.count("*").alias("n_teams_in_game"))
    opp = per_team.select(
        "game_id",
        F.col("team_id").alias("opp_team_id"),
        F.col("team_abbr").alias("opp_abbr"),
        F.col("pts").alias("opp_pts"),
    )
    joined = per_team.join(n_teams, "game_id").join(opp, "game_id", "left").where(
        F.col("opp_team_id").isNull() | (F.col("opp_team_id") != F.col("team_id"))
    )
    return (
        joined.join(_final_scores(events), "game_id", "left")
        .withColumn("win", F.col("pts") > F.col("opp_pts"))
        .withColumn("margin", F.col("pts") - F.col("opp_pts"))
        .withColumn(
            "qa_score_match",
            F.coalesce(
                (F.least("pts", "opp_pts") == F.col("final_low"))
                & (F.greatest("pts", "opp_pts") == F.col("final_high")),
                F.lit(False),
            ),
        )
        .withColumn("qa_two_teams", F.col("n_teams_in_game") == 2)
    )


def build_silver(spark: SparkSession, seasons: list[int] | None = None,
                 bronze_dir: Path = BRONZE_DIR, out_dir: Path = SILVER_DIR) -> None:
    bronze = spark.read.parquet(str(bronze_dir / "pbp"))
    if seasons:
        bronze = bronze.where(F.col("season").isin(seasons))

    events_path = str(out_dir / "events")
    clean_events(bronze).write.mode("overwrite").partitionBy("season_type", "season").parquet(events_path)

    events = spark.read.parquet(events_path)
    if seasons:
        events = events.where(F.col("season").isin(seasons))
    made_shots(events).write.mode("overwrite").partitionBy("season_type", "season").parquet(str(out_dir / "made_shots"))
    team_game(events).write.mode("overwrite").partitionBy("season_type", "season").parquet(str(out_dir / "team_game"))
    print("silver listo:", out_dir)
