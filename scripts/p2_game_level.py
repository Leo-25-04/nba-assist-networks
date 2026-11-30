"""P2: ¿la estructura de la red en un partido se asocia a ganarlo, dentro del mismo equipo-temporada?

Unidad: equipo-partido de temporada regular.
Modelo: win ~ z(métrica) + controles + efectos fijos de equipo-temporada.
  - Los EF de equipo-temporada absorben plantilla, entrenador y talento: cada equipo se compara
    solo consigo mismo. Es la respuesta al sesgo "concentración = tener una estrella" de P1.
  - Controles: canastas y triples convertidos, jugadores en la red (volumen), y porcentaje de victorias del
    rival en la temporada sin contar este partido (leave-one-out).
  - z(·): estandarizado dentro de cada equipo-temporada → el coeficiente es el cambio en la
    probabilidad de ganar cuando el equipo juega 1 DE "por encima de su propia media".
Estimadores: probabilidad lineal con EF (within) y SE agrupados por equipo-temporada;
             logit condicional como comprobación de robustez.
Robustez "garbage time": las mismas métricas con las canastas de los cuartos 1-3.

Uso: python scripts/p2_game_level.py   (salidas en reports/ y gold/metrics_team_game_q1q3)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.api as sm  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402
from statsmodels.discrete.conditional_models import ConditionalLogit  # noqa: E402

from nba_graphs.config import GOLD_DIR, REPORTS_DIR, SILVER_DIR  # noqa: E402
from nba_graphs.gold import GAME_KEYS, edges, graph_metrics  # noqa: E402
from nba_graphs.spark_session import get_spark  # noqa: E402

METRICS = ["top1_creator_share", "top1_finisher_share", "gini_out_strength", "gini_in_strength",
           "edge_entropy_norm", "max_pagerank", "density", "reciprocity", "assisted_fg_share"]
# made_fg (no total_ast): fija CUÁNTO anotó el equipo y deja variar CÓMO se repartieron las canastas.
# Con total_ast como control, más proporción asistida implica mecánicamente menos canastas
# (made_fg = total_ast / share) y el coeficiente sale artificialmente negativo.
# made_3pt: las canastas asistidas son más a menudo triples; sin este control parte del efecto
# de "mover el balón" sería simplemente el valor del tiro (3 vs 2 puntos).
CONTROLS = ["made_fg", "made_3pt", "n_nodes", "opp_win_pct_loo"]
MIN_GAMES = 20  # equipo-temporadas con menos partidos se descartan (EF poco informativos)
GAME_KEY_NAMES = [n for n, _ in GAME_KEYS]


def build_game_table(spark, q1q3: bool) -> pd.DataFrame:
    made = spark.read.parquet(str(SILVER_DIR / "made_shots")).where(
        "season_type = 'regular' AND team_id IS NOT NULL"
    )
    if q1q3:
        made = made.where("period <= 3")
        path = str(GOLD_DIR / "metrics_team_game_q1q3")
        graph_metrics(edges(made, GAME_KEY_NAMES), GAME_KEYS).write.mode("overwrite").parquet(path)
        metrics = spark.read.parquet(path)
    else:
        metrics = spark.read.parquet(str(GOLD_DIR / "metrics_team_game")).where("season_type = 'regular'")

    share = made.groupBy("game_id", "team_id").agg(
        F.avg(F.col("is_assisted").cast("double")).alias("assisted_fg_share"),
        F.count("*").alias("made_fg"),
        F.sum((F.col("points") == 3).cast("int")).alias("made_3pt"),
    )
    tg = spark.read.parquet(str(SILVER_DIR / "team_game")).where("season_type = 'regular' AND qa_two_teams")
    season_rec = tg.groupBy("season", "team_id").agg(
        F.count("*").alias("games"), F.sum(F.col("win").cast("int")).alias("wins")
    )
    opp = season_rec.select(
        "season", F.col("team_id").alias("opp_team_id"),
        F.col("games").alias("opp_games"), F.col("wins").alias("opp_wins"),
    )
    games = (
        tg.join(season_rec, ["season", "team_id"])
        .join(opp, ["season", "opp_team_id"])
        # Leave-one-out: récord del rival sin este partido (el rival ganó si nosotros perdimos).
        .withColumn("opp_win_pct_loo",
                    (F.col("opp_wins") - (~F.col("win")).cast("int")) / (F.col("opp_games") - 1))
        .select("season", "game_id", "team_id", "team_abbr", "games",
                F.col("win").cast("int").alias("win"), "margin", "opp_win_pct_loo")
    )
    df = (
        games.join(metrics.drop("season_type"), ["season", "game_id", "team_id"], "left")
        .join(share, ["game_id", "team_id"], "left")
        .toPandas()
    )
    df = df[df["games"] >= MIN_GAMES].copy()
    df["group"] = df["season"].astype(str) + "_" + df["team_id"].astype(str)
    # Partidos sin ninguna asistencia (raro): red vacía → métricas NaN; se excluyen del modelo.
    return df


def within_z(df: pd.DataFrame, col: str) -> pd.Series:
    g = df.groupby("group")[col]
    sd = g.transform("std").replace(0, np.nan)
    return (df[col] - g.transform("mean")) / sd


def fit_lpm(df: pd.DataFrame, metric: str, outcome: str = "win") -> dict:
    cols = [metric] + CONTROLS
    d = df.dropna(subset=cols + [outcome]).copy()
    X = pd.DataFrame({c: within_z(d, c) for c in cols}).fillna(0.0)
    y = d[outcome] - d.groupby("group")[outcome].transform("mean")
    Xd = X - X.groupby(d["group"]).transform("mean")
    fit = sm.OLS(y, Xd).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d["group"])[0]})
    ci = fit.conf_int().loc[metric]
    return {"beta": fit.params[metric], "ci_low": ci[0], "ci_high": ci[1], "p": fit.pvalues[metric], "n": int(fit.nobs)}


def fit_clogit(df: pd.DataFrame, metric: str) -> dict:
    cols = [metric] + CONTROLS
    d = df.dropna(subset=cols).copy()
    X = pd.DataFrame({c: within_z(d, c) for c in cols}).fillna(0.0)
    fit = ConditionalLogit(d["win"].values, X.values, groups=pd.factorize(d["group"])[0]).fit(disp=False)
    return {"clogit_or": float(np.exp(fit.params[0])), "clogit_p": float(fit.pvalues[0])}


def run(df: pd.DataFrame, label: str, clogit: bool) -> pd.DataFrame:
    rows = []
    for m in METRICS:
        r = {"sample": label, "metric": m}
        r.update(fit_lpm(df, m))
        mg = fit_lpm(df, m, outcome="margin")
        r.update({"beta_margin": mg["beta"], "p_margin": mg["p"]})
        if clogit:
            r.update(fit_clogit(df, m))
        rows.append(r)
    return pd.DataFrame(rows)


def main() -> None:
    # --clogit añade el logit condicional (robustez). Es lento: ~35 min para el histórico.
    clogit = "--clogit" in sys.argv
    spark = get_spark()
    full = build_game_table(spark, q1q3=False)
    q13 = build_game_table(spark, q1q3=True)
    spark.stop()

    print(f"equipo-partidos: {len(full):,} | equipo-temporadas: {full['group'].nunique():,}")
    res = pd.concat([run(full, "partido completo", clogit), run(q13, "cuartos 1-3", clogit)], ignore_index=True)
    REPORTS_DIR.mkdir(exist_ok=True)
    res.to_csv(REPORTS_DIR / "p2_game_level.csv", index=False)

    pd.set_option("display.width", 200)
    show = res.assign(
        beta_pp=(res["beta"] * 100).round(2),
        ci_pp=("[" + (res["ci_low"] * 100).round(2).astype(str) + ", " + (res["ci_high"] * 100).round(2).astype(str) + "]"),
        margin_pts=res["beta_margin"].round(2),
        p=res["p"].map(lambda x: f"{x:.1e}"),
    )
    cols = ["sample", "metric", "beta_pp", "ci_pp", "p", "margin_pts", "n"]
    if clogit:
        show["clogit_or"] = res["clogit_or"].round(3)
        cols.insert(-1, "clogit_or")
    show = show[cols]
    print("\n== P2: efecto de +1 DE (dentro del equipo-temporada) ==")
    print("beta_pp = cambio en probabilidad de ganar (puntos porcentuales); margin_pts = cambio en margen")
    print(show.to_string(index=False))


if __name__ == "__main__":
    main()
