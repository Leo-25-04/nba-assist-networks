import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_graphs.metrics import gini, graph_metrics, make_group_fn, normalized_entropy  # noqa: E402


def _edges(rows):
    return pd.DataFrame(rows, columns=["assister_id", "scorer_id", "ast", "pts"])


def test_gini_extremes():
    assert gini([5, 5, 5, 5]) == 0
    assert math.isclose(gini([0, 0, 0, 10]), 0.75)  # máximo para n=4 es (n-1)/n
    assert math.isnan(gini([0, 0]))


def test_entropy():
    assert math.isclose(normalized_entropy([3, 3, 3]), 1.0)
    assert normalized_entropy([7]) == 0.0
    assert normalized_entropy([100, 1]) < 0.2


def test_star_vs_distributed():
    # Red concentrada: el jugador 1 asiste a todos.
    star = graph_metrics(_edges([(1, 2, 10, 20), (1, 3, 10, 20), (1, 4, 10, 20)]))
    # Red distribuida: ciclo con reciprocidad.
    dist = graph_metrics(_edges([(1, 2, 5, 10), (2, 1, 5, 10), (2, 3, 5, 10), (3, 2, 5, 10), (3, 4, 5, 10), (4, 3, 5, 10)]))
    assert star["top1_creator_share"] == 1.0
    assert star["top_creator_id"] == 1
    assert star["reciprocity"] == 0
    assert dist["reciprocity"] == 1
    assert star["gini_out_strength"] > dist["gini_out_strength"]
    assert star["total_ast"] == 30 and star["total_ast_pts"] == 60
    assert star["n_nodes"] == 4 and star["n_edges"] == 3


def test_empty_graph():
    m = graph_metrics(_edges([]))
    assert m["n_nodes"] == 0 and m["total_ast"] == 0


def test_group_fn_keeps_keys():
    pdf = _edges([(1, 2, 3, 6)]).assign(season=2016, season_type="regular", team_id=99)
    out = make_group_fn(["season", "season_type", "team_id"])(pdf)
    assert out.iloc[0]["team_id"] == 99 and out.iloc[0]["n_edges"] == 1
