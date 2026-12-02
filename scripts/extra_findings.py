"""Hallazgos adicionales (exploratorios) para el informe y la presentación.

- Equipos más heliocéntricos (mayor proporción de asistencias del creador principal).
- Playoffs vs. temporada regular: ¿el mismo equipo concentra más la creación en playoffs?
- Duplas pasador → anotador con más asistencias (1996-97 → 2024-25).

Uso: python scripts/extra_findings.py   (salida en reports/extra_findings.txt)
"""
from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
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
    pd.set_option("display.width", 200)
    ms = rd(SILVER_DIR / "made_shots", columns=["season", "season_type", "scorer_id", "scorer_name"])
    names = ms.drop_duplicates("scorer_id").set_index("scorer_id")["scorer_name"]
    panel = rd(GOLD_DIR / "team_season_panel")
    rs = panel[panel.season_type == "regular"].copy()
    rs["creator"] = rs.top_creator_id.map(names)

    print("== Equipos más heliocéntricos (proporción del top-1 creador, temporada regular) ==")
    print(rs.nlargest(10, "top1_creator_share")[
        ["season", "team_abbr", "creator", "top1_creator_share", "win_pct"]].round(3).to_string(index=False))

    po = panel[panel.season_type == "playoffs"][["season", "team_id", "top1_creator_share", "total_ast"]]
    m = rs.merge(po, on=["season", "team_id"], suffixes=("_rs", "_po"))
    m = m[m.total_ast_po >= 60]  # al menos ~3 partidos de playoffs
    d = m.top1_creator_share_po - m.top1_creator_share_rs
    print(f"\n== Playoffs vs. temporada regular (mismo equipo-temporada, n = {len(m)}) ==")
    print(f"top-1 creador: RS {m.top1_creator_share_rs.mean():.3f} -> PO {m.top1_creator_share_po.mean():.3f} | "
          f"diferencia media {d.mean():+.3f} | equipos que concentran más en playoffs: {(d > 0).mean():.0%}")

    e = rd(GOLD_DIR / "edges_team_season")
    e = e[e.season_type == "regular"]
    duo = e.groupby(["assister_id", "scorer_id"]).agg(
        ast=("ast", "sum"), seasons=("season", "nunique"), first=("season", "min"), last=("season", "max")
    ).reset_index()
    duo["pareja"] = duo.assister_id.map(names) + " -> " + duo.scorer_id.map(names)
    print("\n== Duplas pasador -> anotador con más asistencias (temporada regular, desde 1996-97) ==")
    print(duo.nlargest(10, "ast")[["pareja", "ast", "seasons", "first", "last"]].to_string(index=False))


if __name__ == "__main__":
    buf = io.StringIO()
    with redirect_stdout(buf):
        main()
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "extra_findings.txt").write_text(buf.getvalue(), encoding="utf-8")
    print(buf.getvalue())
