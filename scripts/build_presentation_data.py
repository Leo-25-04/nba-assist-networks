"""Genera presentacion/assets/js/data.js con los datos reales que usa la presentación.

Lee solo archivos de reports/ (no necesita Spark). Uso: python scripts/build_presentation_data.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / "reports"
OUT = ROOT / "presentacion" / "assets" / "js" / "data.js"


def rows(name: str) -> list[dict]:
    with open(REP / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def r3(x: str | float) -> float:
    return round(float(x), 4)


def parse_extra() -> tuple[list, list]:
    txt = (REP / "extra_findings.txt").read_text(encoding="utf-8")
    helio, duos = [], []
    sec = None
    for line in txt.splitlines():
        if line.startswith("== Equipos"):
            sec = "h"
            continue
        if line.startswith("== Duplas"):
            sec = "d"
            continue
        if line.startswith("=="):
            sec = None
            continue
        m = re.match(r"\s*(\d{4})\s+(\w{3})\s+(.+?)\s+(0\.\d+)\s+(0\.\d+)\s*$", line)
        if sec == "h" and m:
            helio.append({"season": int(m[1]), "team": m[2], "player": m[3],
                          "share": float(m[4]), "win": float(m[5])})
        m = re.match(r"\s*(.+?) -> (.+?)\s+(\d+)\s+(\d+)\s+(\d{4})\s+(\d{4})\s*$", line)
        if sec == "d" and m:
            duos.append({"from": m[1].strip(), "to": m[2].strip(), "ast": int(m[3]),
                         "seasons": int(m[4]), "first": int(m[5]), "last": int(m[6])})
    return helio, duos


def main() -> None:
    deck = json.loads((REP / "deck_data.json").read_text(encoding="utf-8"))
    helio, duos = parse_extra()
    q = rows("quality_report.csv")
    data = {
        "totals": {
            "bronze_rows": sum(int(r["bronze_rows"]) for r in q),
            "silver_events": sum(int(r["silver_events"]) for r in q),
            "games": sum(int(r["games"]) for r in q),
            "made_fg": sum(int(r["made_fg"]) for r in q),
            "duplicates": sum(int(r["duplicate_rows"]) for r in q),
            "team_games": int(rows("p2_game_level.csv")[0]["n"]),
            "team_seasons": deck["n_team_seasons"],
        },
        "quality": [{"type": r["season_type"], "season": int(r["season"]), "games": int(r["games"]),
                     "match": r3(r["score_match_rate"]), "dups": int(r["duplicate_rows"])} for r in q],
        "trend": [{"season": int(r["season"]), "creator": r3(r["top1_creator_share"]),
                   "assisted": r3(r["assisted_fg_share"])} for r in rows("trend_by_season.csv")],
        "reliability": [{"metric": r["metric"], "rel": r3(r["reliability"])} for r in rows("bootstrap_reliability.csv")],
        "p2": [{"metric": r["metric"], "beta": r3(r["beta"]), "lo": r3(r["ci_low"]), "hi": r3(r["ci_high"]),
                "p": float(r["p"])} for r in rows("p2_game_level.csv") if r["sample"] == "partido completo"],
        "p1": [{"metric": r["metric"], "beta": r3(r["beta_per_sd"]), "lo": r3(r["ci_low"]), "hi": r3(r["ci_high"])}
               for r in rows("p1_preliminary.csv") if r["model"] == "B"],
        "case": {r[""]: {"GSW": r3(r["GSW"]), "CLE": r3(r["CLE"]), "diff": r3(r["diff_GSW_minus_CLE"]),
                         "lo": r3(r["ci_low"]), "hi": r3(r["ci_high"])} for r in rows("case_gsw_cle_2016.csv")},
        "deciles": deck["deciles"],
        "networks": {"GSW": deck["GSW"], "CLE": deck["CLE"]},
        "playoffs": deck["playoff_pairs"],
        "helio": helio,
        "duos": duos,
    }
    OUT.write_text("/* Generado por scripts/build_presentation_data.py a partir de reports/. No editar a mano. */\n"
                   "window.DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n",
                   encoding="utf-8")
    print(OUT, OUT.stat().st_size, "bytes;", data["totals"], len(helio), len(duos))


if __name__ == "__main__":
    main()
