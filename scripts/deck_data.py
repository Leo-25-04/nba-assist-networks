"""Datos compactos para la presentación (redes GSW/CLE 2016-17, deciles, ejemplos).

Uso: python scripts/deck_data.py   (salida JSON en reports/deck_data.json)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from nba_graphs.config import GOLD_DIR, REPORTS_DIR, SILVER_DIR  # noqa: E402


def rd(path: Path, **kw) -> pd.DataFrame:
    d = pd.read_parquet(path, **kw)
    d["season"] = d["season"].astype(int)
    d["season_type"] = d["season_type"].astype(str)
    return d


def main() -> None:
    ms = rd(SILVER_DIR / "made_shots", columns=["season", "season_type", "scorer_id", "scorer_name"])
    names = ms.drop_duplicates("scorer_id").set_index("scorer_id")["scorer_name"]
    panel = rd(GOLD_DIR / "team_season_panel")
    rs = panel[panel.season_type == "regular"].copy()
    out: dict = {}

    # Redes GSW y CLE 2016-17 (temporada regular): 8 jugadores con más asistencias dadas+recibidas.
    e = rd(GOLD_DIR / "edges_team_season")
    e = e[(e.season_type == "regular") & (e.season == 2016)]
    abbr = rs[rs.season == 2016].set_index("team_id")["team_abbr"]
    for team in ["GSW", "CLE"]:
        tid = abbr[abbr == team].index[0]
        t = e[e.team_id == tid]
        vol = t.groupby("assister_id").ast.sum().add(t.groupby("scorer_id").ast.sum(), fill_value=0)
        top = vol.nlargest(8).index
        tt = t[t.assister_id.isin(top) & t.scorer_id.isin(top)]
        out[team] = {
            "nodes": [{"id": int(p), "name": names.get(p, str(p)),
                       "given": int(t[t.assister_id == p].ast.sum()),
                       "received": int(t[t.scorer_id == p].ast.sum())} for p in top],
            "edges": [[int(a), int(s), int(w)] for a, s, w in tt[["assister_id", "scorer_id", "ast"]].values if w >= 15],
            "total_ast": int(t.ast.sum()),
        }

    # Deciles de concentración del creador vs. % de victorias (862 equipo-temporadas).
    rs["dec"] = pd.qcut(rs.top1_creator_share, 10, labels=False)
    out["deciles"] = rs.groupby("dec").agg(share=("top1_creator_share", "mean"),
                                           win=("win_pct", "mean"), n=("win_pct", "size")).round(3).reset_index().to_dict("records")
    # Quintiles de cantidad de anotadores distintos (n_nodes) vs. % de victorias.
    if "n_nodes" in rs:
        rs["q"] = pd.qcut(rs.n_nodes, 5, labels=False, duplicates="drop")
        out["nodes_quintiles"] = rs.groupby("q").agg(nodes=("n_nodes", "mean"), win=("win_pct", "mean")).round(3).reset_index().to_dict("records")
    out["n_team_seasons"] = int(len(rs))

    # Pares temporada regular -> playoffs del mismo equipo-temporada (mismo filtro que extra_findings.py).
    po = panel[panel.season_type == "playoffs"][["season", "team_id", "top1_creator_share", "total_ast"]]
    m = rs.merge(po, on=["season", "team_id"], suffixes=("_rs", "_po"))
    m = m[m.total_ast_po >= 60]
    out["playoff_pairs"] = m[["top1_creator_share_rs", "top1_creator_share_po"]].round(3).values.tolist()
    print(json.dumps(out, ensure_ascii=False))
    (REPORTS_DIR / "deck_data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
