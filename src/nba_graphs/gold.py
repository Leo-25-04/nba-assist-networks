"""GOLD: aristas agregadas, métricas de red por grafo y panel equipo-temporada.

Las métricas se calculan en paralelo: un grupo de Spark = un grafo, procesado con NetworkX
dentro de applyInPandas. No hay dependencias entre grupos, así que escala con los ejecutores.
"""
from __future__ import annotations

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from .config import GOLD_DIR, MIN_ASSISTS_GAME_GRAPH, SILVER_DIR
from .metrics import make_group_fn, spark_schema

GAME_KEYS = [("season", "int"), ("season_type", "string"), ("team_id", "long"), ("game_id", "string")]
SEASON_KEYS = [("season", "int"), ("season_type", "string"), ("team_id", "long")]


def edges(made: DataFrame, keys: list[str]) -> DataFrame:
    """Aristas dirigidas asistente → anotador con peso = asistencias y puntos generados."""
    return (
        made.where("is_assisted")
        .groupBy(*keys, "assister_id", "scorer_id")
        .agg(F.count("*").alias("ast"), F.sum("points").alias("pts"))
    )


def graph_metrics(edges_df: DataFrame, key_spec: list[tuple[str, str]]) -> DataFrame:
    names = [n for n, _ in key_spec]
    casted = edges_df.select(*[F.col(n).cast(t).alias(n) for n, t in key_spec], "assister_id", "scorer_id", "ast", "pts")
    return casted.groupBy(*names).applyInPandas(make_group_fn(names), schema=spark_schema(key_spec))


def assisted_share(made: DataFrame, keys: list[str]) -> DataFrame:
    return made.groupBy(*keys).agg(
        F.count("*").alias("made_fg"),
        F.avg(F.col("is_assisted").cast("double")).alias("assisted_fg_share"),
    )


def team_season_panel(spark: SparkSession, gold_dir: Path, silver_dir: Path) -> DataFrame:
    tg = spark.read.parquet(str(silver_dir / "team_game")).where("qa_two_teams")
    results = tg.groupBy("season", "season_type", "team_id").agg(
        F.first("team_abbr", ignorenulls=True).alias("team_abbr"),
        F.count("*").alias("games"),
        F.sum(F.col("win").cast("int")).alias("wins"),
        F.avg("margin").alias("avg_margin"),
        F.avg(F.col("qa_score_match").cast("double")).alias("score_match_rate"),
    ).withColumn("win_pct", F.col("wins") / F.col("games"))

    season_m = spark.read.parquet(str(gold_dir / "metrics_team_season"))
    game_m = (
        spark.read.parquet(str(gold_dir / "metrics_team_game"))
        .where(F.col("total_ast") >= MIN_ASSISTS_GAME_GRAPH)
        .groupBy("season", "season_type", "team_id")
        .agg(
            F.avg("top1_creator_share").alias("game_avg_top1_creator_share"),
            F.avg("gini_out_strength").alias("game_avg_gini_out"),
            F.avg("edge_entropy_norm").alias("game_avg_edge_entropy"),
            F.avg("total_ast").alias("game_avg_ast"),
        )
    )
    share = spark.read.parquet(str(gold_dir / "assisted_share_team_season"))
    keys = ["season", "season_type", "team_id"]
    return results.join(season_m, keys, "left").join(game_m, keys, "left").join(share, keys, "left")


def build_gold(spark: SparkSession, seasons: list[int] | None = None,
               silver_dir: Path = SILVER_DIR, out_dir: Path = GOLD_DIR) -> None:
    made = spark.read.parquet(str(silver_dir / "made_shots")).where(F.col("team_id").isNotNull())
    if seasons:
        made = made.where(F.col("season").isin(seasons))

    game_keys = [n for n, _ in GAME_KEYS]
    season_keys = [n for n, _ in SEASON_KEYS]

    def write(df: DataFrame, name: str) -> None:
        df.write.mode("overwrite").partitionBy("season_type", "season").parquet(str(out_dir / name))
        print("  gold/" + name)

    write(edges(made, game_keys), "edges_team_game")
    write(edges(made, season_keys), "edges_team_season")
    write(assisted_share(made, season_keys), "assisted_share_team_season")

    eg = spark.read.parquet(str(out_dir / "edges_team_game"))
    es = spark.read.parquet(str(out_dir / "edges_team_season"))
    if seasons:
        eg, es = eg.where(F.col("season").isin(seasons)), es.where(F.col("season").isin(seasons))
    write(graph_metrics(eg, GAME_KEYS), "metrics_team_game")
    write(graph_metrics(es, SEASON_KEYS), "metrics_team_season")

    panel = team_season_panel(spark, out_dir, silver_dir)
    if seasons:
        panel = panel.where(F.col("season").isin(seasons))
    write(panel, "team_season_panel")
