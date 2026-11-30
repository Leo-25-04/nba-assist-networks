"""Prueba las transformaciones silver con un partido sintético en memoria (sin archivos)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

pyspark = pytest.importorskip("pyspark")

from nba_graphs.silver import clean_events, made_shots, team_game  # noqa: E402

COLS = [
    "GAME_ID", "EVENTNUM", "EVENTMSGTYPE", "EVENTMSGACTIONTYPE", "PERIOD", "PCTIMESTRING",
    "HOMEDESCRIPTION", "VISITORDESCRIPTION", "NEUTRALDESCRIPTION", "SCORE",
    "PLAYER1_ID", "PLAYER1_NAME", "PLAYER1_TEAM_ID", "PLAYER1_TEAM_ABBREVIATION",
    "PLAYER2_ID", "PLAYER2_NAME", "PLAYER2_TEAM_ID", "PLAYER3_ID", "PLAYER3_TEAM_ID",
    "season", "season_type",
]
GSW, CLE = "1610612744", "1610612739"


def row(evn, typ, desc_home, desc_vis, score, p1, p1team, abbr, p2=None, p2team=None, p2name=None):
    return ("21600001", str(evn), str(typ), "1", "1", "11:00", desc_home, desc_vis, None, score,
            p1, f"P{p1}", p1team, abbr, p2, p2name, p2team, None, None, 2016, "regular")


@pytest.fixture(scope="module")
def spark():
    import os
    from pyspark.sql import SparkSession
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)  # necesario en Windows
    s =SparkSession.builder.master("local[1]").appName("tests").getOrCreate()
    yield s
    s.stop()


@pytest.fixture(scope="module")
def events(spark):
    rows = [
        # Curry triple asistido por Green
        row(1, 1, "Curry 26' 3PT Jump Shot (3 PTS) (Green 1 AST)", None, "0 - 3", "201939", GSW, "GSW", "203110", GSW, "Green"),
        # Duplicado exacto del evento 1
        row(1, 1, "Curry 26' 3PT Jump Shot (3 PTS) (Green 1 AST)", None, "0 - 3", "201939", GSW, "GSW", "203110", GSW, "Green"),
        # LeBron bandeja sin asistencia
        row(2, 1, None, "James Layup (2 PTS)", "2 - 3", "2544", CLE, "CLE"),
        # Asistencia inválida: PLAYER2 de otro equipo
        row(3, 1, None, "Love Jump Shot (2 PTS) (Curry 1 AST)", "4 - 3", "201567", CLE, "CLE", "201939", GSW, "Curry"),
        # Tiro libre convertido y fallado
        row(4, 3, "Thompson Free Throw 1 of 2 (1 PTS)", None, "4 - 4", "202691", GSW, "GSW"),
        row(5, 3, "MISS Thompson Free Throw 2 of 2", None, None, "202691", GSW, "GSW"),
        # TL con descripción incompleta (caso real 0021600026): no suma puntos
        row(6, 3, None, "Free Throw 2 of 2", None, "2544", CLE, "CLE"),
        # Evento fuera de orden: un SCORE antiguo con EVENTNUM mayor no debe tomarse como final
        row(7, 6, "Curry personal foul", None, "0 - 3", "201939", GSW, "GSW"),
    ]
    # Bronze guarda todo como string (season es int por la partición).
    schema = ", ".join(f"{c} {'int' if c == 'season' else 'string'}" for c in COLS)
    bronze = spark.createDataFrame(rows, schema)
    return clean_events(bronze).cache()


def test_dedup(events):
    assert events.count() == 7
    assert events.first()["game_id"] == "0021600001"


def test_made_shots(events):
    ms = {r["eventnum"]: r for r in made_shots(events).collect()}
    assert ms[1]["is_assisted"] and ms[1]["assister_id"] == 203110 and ms[1]["points"] == 3
    assert not ms[2]["is_assisted"] and ms[2]["points"] == 2
    assert not ms[3]["is_assisted"] and ms[3]["qa_cross_team_assist"]
    assert not ms[1]["qa_assist_text_mismatch"]


def test_team_game_reconciliation(events):
    tg = {r["team_abbr"]: r for r in team_game(events).collect()}
    assert tg["GSW"]["pts"] == 4 and tg["CLE"]["pts"] == 4
    assert tg["GSW"]["qa_score_match"] and tg["GSW"]["qa_two_teams"]
    assert tg["GSW"]["opp_abbr"] == "CLE"
