"""Bootstrap por partidos de las métricas de red equipo-temporada + caso GSW vs. CLE 2016-17.

1. Para cada equipo-temporada de temporada regular se remuestrean sus partidos con reemplazo
   (B réplicas), se reconstruye la red sumando las aristas de los partidos elegidos y se
   recalculan las métricas. Un grupo de Spark = un equipo-temporada (applyInPandas), así que
   las ~860 × B redes se calculan en paralelo.
2. Fiabilidad de cada métrica: 1 - media(SE²) / var(estimación). Mide qué parte de las diferencias
   entre equipos es señal y no ruido de muestreo.
3. Caso GSW vs. CLE 2016-17: diferencia de cada métrica con IC 95% (bootstrap independiente).

Uso: python scripts/bootstrap.py [--B 300]
Salidas: gold/bootstrap_team_season, reports/bootstrap_reliability.csv, reports/case_gsw_cle_2016.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from nba_graphs.config import GOLD_DIR, REPORTS_DIR  # noqa: E402
from nba_graphs.metrics import graph_metrics  # noqa: E402
from nba_graphs.spark_session import get_spark  # noqa: E402

METRICS = ["top1_creator_share", "top1_finisher_share", "gini_out_strength", "gini_in_strength",
           "edge_entropy_norm", "density", "reciprocity", "max_pagerank"]
GSW, CLE = 1610612744, 1610612739


def resample_edges(pdf: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Red de una réplica: partidos con reemplazo; un partido elegido k veces cuenta k veces."""
    games = pdf["game_id"].unique()
    counts = pd.Series(rng.choice(games, size=games.size, replace=True)).value_counts()
    w = pdf["game_id"].map(counts).fillna(0)
    rep = pdf.assign(ast=pdf["ast"] * w, pts=pdf["pts"] * w)
    return rep.groupby(["assister_id", "scorer_id"], as_index=False)[["ast", "pts"]].sum()


def draws(pdf: pd.DataFrame, B: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame([{m: graph_metrics(resample_edges(pdf, rng))[m] for m in METRICS} for _ in range(B)])


def make_boot_fn(B: int):
    def fn(pdf: pd.DataFrame) -> pd.DataFrame:
        season, team = int(pdf["season"].iloc[0]), int(pdf["team_id"].iloc[0])
        full = graph_metrics(pdf.groupby(["assister_id", "scorer_id"], as_index=False)[["ast", "pts"]].sum())
        d = draws(pdf, B, seed=season * 100_000 + team % 100_000)
        return pd.DataFrame({
            "season": season, "team_id": team, "metric": METRICS,
            "estimate": [full[m] for m in METRICS],
            "se": [d[m].std(ddof=1) for m in METRICS],
            "ci_low": [d[m].quantile(0.025) for m in METRICS],
            "ci_high": [d[m].quantile(0.975) for m in METRICS],
            "B": B,
        })
    return fn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--B", type=int, default=300)
    B = ap.parse_args().B

    spark = get_spark()
    eg = spark.read.parquet(str(GOLD_DIR / "edges_team_game")).where("season_type = 'regular'").select(
        "season", "team_id", "game_id", "assister_id", "scorer_id", "ast", "pts"
    )
    schema = ("season int, team_id long, metric string, estimate double, se double, "
              "ci_low double, ci_high double, B int")
    out = str(GOLD_DIR / "bootstrap_team_season")
    eg.groupBy("season", "team_id").applyInPandas(make_boot_fn(B), schema).write.mode("overwrite").parquet(out)
    boot = spark.read.parquet(out).toPandas()
    case_edges = eg.where(f"season = 2016 AND team_id IN ({GSW}, {CLE})").toPandas()
    spark.stop()

    # Fiabilidad entre equipos (dentro de cada temporada, para no mezclar tendencias históricas).
    boot["est_dm"] = boot["estimate"] - boot.groupby(["season", "metric"])["estimate"].transform("mean")
    rel = boot.groupby("metric").apply(
        lambda g: pd.Series({
            "teams_seasons": len(g),
            "between_sd": g["est_dm"].std(),
            "mean_se": g["se"].mean(),
            "reliability": 1 - (g["se"] ** 2).mean() / g["est_dm"].var(),
        }),
        include_groups=False,
    ).sort_values("reliability", ascending=False)
    REPORTS_DIR.mkdir(exist_ok=True)
    rel.round(4).to_csv(REPORTS_DIR / "bootstrap_reliability.csv")
    print(f"== Fiabilidad de las métricas equipo-temporada (B = {B}) ==")
    print(rel.round(3).to_string())

    # Caso GSW vs. CLE con más réplicas.
    Bc = max(B, 2000)
    dg = draws(case_edges[case_edges.team_id == GSW], Bc, seed=1)
    dc = draws(case_edges[case_edges.team_id == CLE], Bc, seed=2)
    pt = boot[boot.season == 2016].pivot(index="metric", columns="team_id", values="estimate")
    diff = dg - dc
    case = pd.DataFrame({
        "GSW": pt[GSW], "CLE": pt[CLE], "diff_GSW_minus_CLE": pt[GSW] - pt[CLE],
        "ci_low": diff.quantile(0.025), "ci_high": diff.quantile(0.975),
        "share_draws_GSW_gt_CLE": (diff > 0).mean(),
    }).loc[METRICS]
    case.round(4).to_csv(REPORTS_DIR / "case_gsw_cle_2016.csv")
    print(f"\n== GSW vs. CLE 2016-17 (B = {Bc}) ==")
    print(case.round(3).to_string())


if __name__ == "__main__":
    main()
