"""Primer vistazo al panel equipo-temporada (exploratorio, no es el análisis final).

- Tendencia histórica: mediana por temporada de las métricas de red.
- P1 preliminar: win_pct ~ métrica + efectos fijos de temporada (una regresión por métrica,
  métricas estandarizadas dentro de cada temporada).

Uso: python scripts/first_look.py   (salidas en reports/)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402

from nba_graphs.config import GOLD_DIR, REPORTS_DIR  # noqa: E402
from nba_graphs.spark_session import get_spark  # noqa: E402

METRICS = [
    "total_ast", "assisted_fg_share", "top1_creator_share", "top1_finisher_share",
    "gini_out_strength", "gini_in_strength", "edge_entropy_norm", "density", "reciprocity", "max_pagerank",
]


def main() -> None:
    spark = get_spark()
    panel = spark.read.parquet(str(GOLD_DIR / "team_season_panel")).where("season_type = 'regular'").toPandas()
    spark.stop()
    REPORTS_DIR.mkdir(exist_ok=True)

    trend = panel.groupby("season")[METRICS + ["games"]].median().round(4)
    trend.insert(0, "teams", panel.groupby("season").size())
    trend.to_csv(REPORTS_DIR / "trend_by_season.csv")
    print("== Mediana por temporada ==")
    print(trend[["teams", "games", "total_ast", "assisted_fg_share", "top1_creator_share",
                 "gini_out_strength", "edge_entropy_norm", "density"]].to_string())

    zs = lambda s: (s - s.mean()) / s.std(ddof=0)  # noqa: E731
    print("\ncorr(n_nodes, win_pct) =", round(panel["n_nodes"].corr(panel["win_pct"]), 3))

    # Modelo A: solo efectos fijos de temporada.
    # Modelo B: + tamaño de la red (jugadores distintos). Los equipos malos rotan más jugadores
    #           (lesiones, traspasos, tanking), lo que "reparte" la red mecánicamente.
    rows = []
    for m in METRICS:
        d = panel[["season", "win_pct", "n_nodes", m]].dropna().copy()
        d["z"] = d.groupby("season")[m].transform(zs)
        d["z_nodes"] = d.groupby("season")["n_nodes"].transform(zs)
        for model, formula in [("A", "win_pct ~ z + C(season)"), ("B", "win_pct ~ z + z_nodes + C(season)")]:
            fit = smf.ols(formula, data=d).fit(cov_type="HC1")
            rows.append({
                "metric": m, "model": model, "n": int(fit.nobs), "beta_per_sd": fit.params["z"],
                "ci_low": fit.conf_int().loc["z", 0], "ci_high": fit.conf_int().loc["z", 1],
                "p_value": fit.pvalues["z"],
            })
    res = pd.DataFrame(rows)
    res.to_csv(REPORTS_DIR / "p1_preliminary.csv", index=False)
    print("\n== P1 preliminar: cambio en win_pct por +1 DE de la métrica (EF temporada, SE robustos) ==")
    print("   A = solo EF de temporada | B = A + tamaño de la red")
    wide = res.pivot(index="metric", columns="model", values=["beta_per_sd", "p_value"]).round(4)
    print(wide.sort_values(("beta_per_sd", "B")).to_string())


if __name__ == "__main__":
    main()
