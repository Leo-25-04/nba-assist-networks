"""Métricas de red para UN grafo de asistencias (pandas + NetworkX, sin Spark).

Se usan dentro de `applyInPandas`, así que cada llamada recibe las aristas de un solo grafo
(equipo-partido o equipo-temporada) y devuelve una fila. Se pueden probar sin Spark.
"""
from __future__ import annotations

import math

import networkx as nx
import numpy as np
import pandas as pd

METRIC_COLUMNS: list[tuple[str, str]] = [
    ("n_nodes", "int"),
    ("n_edges", "int"),
    ("total_ast", "long"),
    ("total_ast_pts", "long"),
    ("density", "double"),
    ("reciprocity", "double"),
    ("gini_out_strength", "double"),
    ("gini_in_strength", "double"),
    ("edge_entropy_norm", "double"),
    ("top1_creator_share", "double"),
    ("top1_finisher_share", "double"),
    ("top_creator_id", "long"),
    ("top_finisher_id", "long"),
    ("max_pagerank", "double"),
    ("top_pagerank_id", "long"),
]


def gini(values) -> float:
    """Coeficiente de Gini de valores no negativos (0 = reparto igual, →1 = concentrado)."""
    x = np.sort(np.asarray(values, dtype=float))
    n = x.size
    if n == 0 or x.sum() == 0:
        return float("nan")
    idx = np.arange(1, n + 1)
    return float((2 * np.sum(idx * x)) / (n * x.sum()) - (n + 1) / n)


def normalized_entropy(weights) -> float:
    """Entropía de Shannon de los pesos, normalizada a [0, 1] por log(número de aristas)."""
    w = np.asarray(weights, dtype=float)
    w = w[w > 0]
    if w.size <= 1:
        return 0.0 if w.size == 1 else float("nan")
    p = w / w.sum()
    return float(-(p * np.log(p)).sum() / math.log(w.size))


def graph_metrics(edges: pd.DataFrame) -> dict:
    """edges: columnas assister_id, scorer_id, ast, pts (una fila por arista dirigida)."""
    nan = float("nan")
    out = {name: None for name, _ in METRIC_COLUMNS}
    edges = edges[edges["ast"] > 0]
    if edges.empty:
        out.update(n_nodes=0, n_edges=0, total_ast=0, total_ast_pts=0)
        return out

    G = nx.DiGraph()
    for a, s, w, p in edges[["assister_id", "scorer_id", "ast", "pts"]].itertuples(index=False):
        G.add_edge(int(a), int(s), weight=float(w), pts=float(p))

    nodes = list(G.nodes)
    out_s = pd.Series({n: G.out_degree(n, weight="weight") for n in nodes})
    in_s = pd.Series({n: G.in_degree(n, weight="weight") for n in nodes})
    total = float(edges["ast"].sum())

    try:
        pr = nx.pagerank(G, weight="weight", max_iter=200)
    except nx.PowerIterationFailedConvergence:
        pr = {}

    out.update(
        n_nodes=G.number_of_nodes(),
        n_edges=G.number_of_edges(),
        total_ast=int(total),
        total_ast_pts=int(edges["pts"].sum()),
        density=nx.density(G),
        reciprocity=nx.reciprocity(G) if G.number_of_edges() else nan,
        gini_out_strength=gini(out_s.values),
        gini_in_strength=gini(in_s.values),
        edge_entropy_norm=normalized_entropy(edges["ast"].values),
        top1_creator_share=float(out_s.max() / total),
        top1_finisher_share=float(in_s.max() / total),
        top_creator_id=int(out_s.idxmax()),
        top_finisher_id=int(in_s.idxmax()),
        max_pagerank=float(max(pr.values())) if pr else nan,
        top_pagerank_id=int(max(pr, key=pr.get)) if pr else None,
    )
    return out


def spark_schema(key_columns: list[tuple[str, str]]) -> str:
    """Esquema DDL para applyInPandas: claves del grupo + métricas."""
    return ", ".join(f"{n} {t}" for n, t in key_columns + METRIC_COLUMNS)


def make_group_fn(key_names: list[str]):
    """Devuelve la función para groupBy(keys).applyInPandas(fn, schema)."""
    cols = key_names + [n for n, _ in METRIC_COLUMNS]

    def fn(pdf: pd.DataFrame) -> pd.DataFrame:
        row = {k: pdf[k].iloc[0] for k in key_names}
        row.update(graph_metrics(pdf))
        return pd.DataFrame([row], columns=cols)

    return fn
