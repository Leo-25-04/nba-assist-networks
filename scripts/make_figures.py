"""Gráficas estáticas del informe (PNG) en reports/figures/.

Requiere haber ejecutado: run_pipeline.py, p2_game_level.py y bootstrap.py.
Lee Parquet directamente con pandas/pyarrow (no necesita Spark).

Paleta: gris = liga; azul (#2a78d6) = GSW / serie 1; naranja (#eb6834) = CLE / serie 2.
Un solo eje por gráfica; el texto usa tinta neutra, nunca el color de la serie.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from nba_graphs.config import GOLD_DIR, REPORTS_DIR, SILVER_DIR  # noqa: E402

FIG_DIR = REPORTS_DIR / "figures"
SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8984", "#e6e5e1"
LEAGUE, BLUE, ORANGE = "#b9b8b3", "#2a78d6", "#eb6834"
GSW, CLE = 1610612744, 1610612739
METRIC_ES = {
    "top1_creator_share": "Proporción del top-1 creador",
    "top1_finisher_share": "Proporción del top-1 finalizador",
    "gini_out_strength": "Gini de creación",
    "gini_in_strength": "Gini de finalización",
    "edge_entropy_norm": "Entropía de aristas",
    "max_pagerank": "PageRank máximo",
    "density": "Densidad",
    "reciprocity": "Reciprocidad",
    "assisted_fg_share": "Proporción de canastas asistidas",
}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "legend.labelcolor": INK2,
})


def read(name: str, base: Path = GOLD_DIR, **kw) -> pd.DataFrame:
    df = pd.read_parquet(base / name, **kw)
    # Las columnas de partición llegan como categóricas.
    if "season" in df:
        df["season"] = df["season"].astype(int)
    if "season_type" in df:
        df["season_type"] = df["season_type"].astype(str)
    return df


def save(fig, name: str, source: str) -> None:
    fig.text(0.01, 0.005, source, fontsize=7.5, color=MUTED, ha="left", va="bottom")
    fig.savefig(FIG_DIR / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("  ", FIG_DIR / name)


def fig_trend(panel: pd.DataFrame) -> None:
    """P3: dos paneles (escalas distintas → nunca doble eje). Mediana + rango intercuartílico."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for ax, col, title, step in [
        (axes[0], "top1_creator_share", "Proporción de asistencias del creador principal", 0.05),
        (axes[1], "assisted_fg_share", "Proporción de canastas asistidas", 0.02),
    ]:
        ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(step))
        g = panel.groupby("season")[col]
        q1, med, q3 = g.quantile(0.25), g.median(), g.quantile(0.75)
        x = med.index + 0.5  # 2016 → temporada 2016-17
        ax.fill_between(x, q1, q3, color=BLUE, alpha=0.14, linewidth=0)
        ax.plot(x, med, color=BLUE, linewidth=2)
        ax.set_title(title)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.set_xlim(1996, 2025.5)
        for yr in (x.min(), x.max()):
            ax.annotate(f"{med.loc[yr - 0.5]:.0%}", (yr, med.loc[yr - 0.5]), textcoords="offset points",
                        xytext=(0, 8), ha="center", fontsize=9, color=INK)
    axes[0].text(0.02, 0.04, "Línea: mediana de los equipos · banda: percentiles 25–75",
                 transform=axes[0].transAxes, fontsize=8, color=INK2)
    fig.suptitle("Las redes de asistencias se han vuelto más repartidas (1996-97 → 2024-25)",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    save(fig, "fig1_tendencia_historica.png", "Fuente: play-by-play stats.nba.com (réplica shufinskiy/nba_data). Temporada regular, 862 equipo-temporadas.")


def fig_p1(panel: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    ax.scatter(panel["top1_creator_share"], panel["win_pct"], s=14, color=LEAGUE, alpha=0.7,
               linewidths=0, label="Equipo-temporada")
    for team, color, abbr in [(GSW, BLUE, "GSW"), (CLE, ORANGE, "CLE")]:
        r = panel[(panel.season == 2016) & (panel.team_id == team)].iloc[0]
        ax.scatter(r.top1_creator_share, r.win_pct, s=70, color=color, edgecolor=SURFACE, linewidth=2, zorder=3)
        ax.annotate(f"{abbr} 2016-17", (r.top1_creator_share, r.win_pct), textcoords="offset points",
                    xytext=(8, 4), fontsize=9, color=INK, fontweight="bold")
    b, a = np.polyfit(panel["top1_creator_share"], panel["win_pct"], 1)
    xs = np.linspace(panel["top1_creator_share"].min(), panel["top1_creator_share"].max(), 50)
    ax.plot(xs, a + b * xs, color=INK2, linewidth=1.2, linestyle="--")
    ax.annotate("tendencia lineal", (xs[-1], a + b * xs[-1]), textcoords="offset points", xytext=(-4, 6),
                ha="right", fontsize=8, color=INK2)
    ax.set_xlabel("Proporción de asistencias del creador principal")
    ax.set_ylabel("Porcentaje de victorias")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_title("P1 · Entre equipos, más concentración se asocia a más victorias", pad=24)
    ax.text(0.0, 1.015, "Refleja sobre todo tener una estrella creadora (ver P2)", transform=ax.transAxes,
            fontsize=9, color=INK2, va="bottom")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    save(fig, "fig2_p1_concentracion_vs_victorias.png", "Temporada regular 1996-97 → 2024-25 · n = 862 equipo-temporadas.")


def fig_p2() -> None:
    res = pd.read_csv(REPORTS_DIR / "p2_game_level.csv")
    order = (res[res["sample"] == "partido completo"].sort_values("beta")["metric"].tolist())
    fig, ax = plt.subplots(figsize=(8.5, 5))
    y = np.arange(len(order))
    for offset, (sample, color, label) in zip((0.17, -0.17), [
        ("partido completo", BLUE, "Partido completo"), ("cuartos 1-3", ORANGE, "Solo cuartos 1–3"),
    ]):
        d = res[res["sample"] == sample].set_index("metric").loc[order]
        ax.errorbar(d["beta"] * 100, y + offset, xerr=[(d["beta"] - d["ci_low"]) * 100, (d["ci_high"] - d["beta"]) * 100],
                    fmt="o", color=color, ecolor=color, elinewidth=2, capsize=0, markersize=6,
                    markeredgecolor=SURFACE, markeredgewidth=1.5, label=label)
    ax.axvline(0, color=INK2, linewidth=1)
    ax.set_yticks(y, [METRIC_ES[m] for m in order])
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Cambio en la probabilidad de ganar por +1 DE (puntos porcentuales) · IC 95%")
    ax.set_title("P2 · Dentro del mismo equipo-temporada: mover el balón sí, concentrar la creación no")
    ax.legend(loc="lower right")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    save(fig, "fig3_p2_efectos_por_partido.png",
         "68,626 equipo-partidos · EF de equipo-temporada · controles: canastas, triples, jugadores, fuerza del rival · SE agrupados.")


def fig_networks() -> None:
    e = read("edges_team_season")
    e = e[(e.season == 2016) & (e.season_type == "regular") & e.team_id.isin([GSW, CLE])]
    ms = read("made_shots", SILVER_DIR, columns=["season", "scorer_id", "scorer_name"])
    names = ms[ms.season == 2016].drop_duplicates("scorer_id").set_index("scorer_id")["scorer_name"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 6))
    for ax, team, color, title in [(axes[0], GSW, BLUE, "Warriors 2016-17"), (axes[1], CLE, ORANGE, "Cavaliers 2016-17")]:
        t = e[e.team_id == team]
        involvement = t.groupby("assister_id")["ast"].sum().add(t.groupby("scorer_id")["ast"].sum(), fill_value=0)
        top = involvement.nlargest(9).index
        t = t[t.assister_id.isin(top) & t.scorer_id.isin(top)]
        G = nx.DiGraph()
        for r in t.itertuples():
            G.add_edge(r.assister_id, r.scorer_id, w=r.ast)
        out_s = dict(G.out_degree(weight="w"))
        pos = nx.circular_layout(sorted(G.nodes, key=lambda n: -out_s.get(n, 0)))
        wmax = t["ast"].max()
        edges_sorted = sorted(G.edges(data=True), key=lambda x: x[2]["w"])
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=[(u, v) for u, v, _ in edges_sorted],
                               width=[0.3 + 5.5 * d["w"] / wmax for _, _, d in edges_sorted],
                               edge_color=[(0.32, 0.32, 0.31, 0.15 + 0.6 * d["w"] / wmax) for _, _, d in edges_sorted],
                               arrows=True, arrowsize=9, connectionstyle="arc3,rad=0.12", node_size=900)
        smax = max(out_s.values())
        nx.draw_networkx_nodes(G, pos, ax=ax, node_color=color, edgecolors=SURFACE, linewidths=2,
                               node_size=[250 + 1500 * out_s.get(n, 0) / smax for n in G.nodes])
        for n, (x, yv) in pos.items():
            nm = names.get(n, str(n)).split(" ")[-1]
            # Etiqueta hacia fuera del círculo, más lejos cuanto más grande el nodo.
            r = 1.2 + 0.16 * out_s.get(n, 0) / smax
            ax.text(x * r, yv * r, nm, ha="center", va="center", fontsize=9, color=INK)
        total = e[e.team_id == team]["ast"].sum()
        top_share = e[e.team_id == team].groupby("assister_id")["ast"].sum().max() / total
        ax.set_title(f"{title}\n{total:,} asistencias · creador principal: {top_share:.0%}", loc="center")
        ax.set_xlim(-1.55, 1.55); ax.set_ylim(-1.4, 1.4); ax.axis("off")
    fig.suptitle("Redes de asistencias (9 jugadores con más participación)", x=0.01, ha="left",
                 fontsize=13, fontweight="bold")
    fig.text(0.01, 0.035, "Tamaño del nodo = asistencias dadas · grosor de la flecha = asistencias de ese pasador a ese anotador",
             fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    save(fig, "fig4_redes_gsw_cle_2016.png", "Temporada regular 2016-17.")


def fig_bootstrap(panel: pd.DataFrame) -> None:
    boot = read("bootstrap_team_season")
    d = boot[(boot.season == 2016) & (boot.metric == "top1_creator_share")].merge(
        panel[panel.season == 2016][["team_id", "team_abbr"]], on="team_id").sort_values("estimate")
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    y = np.arange(len(d))
    colors = [BLUE if t == GSW else ORANGE if t == CLE else LEAGUE for t in d.team_id]
    ax.hlines(y, d.ci_low, d.ci_high, colors=colors, linewidth=2.5)
    ax.scatter(d.estimate, y, color=colors, s=36, zorder=3, edgecolor=SURFACE, linewidth=1.5)
    ax.set_yticks(y, d.team_abbr)
    for lbl, t in zip(ax.get_yticklabels(), d.team_id):
        if t in (GSW, CLE):
            lbl.set_fontweight("bold"); lbl.set_color(INK)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Proporción de asistencias del creador principal · IC 95% bootstrap por partidos")
    rank = {t: i for i, t in enumerate(d.team_id)}  # 0 = más repartido
    n = len(d)
    ax.set_title(f"2016-17 · GSW es el {rank[GSW] + 1}º más repartido de {n}; "
                 f"CLE, el {n - rank[CLE]}º más concentrado")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    save(fig, "fig5_bootstrap_2016.png", f"Temporada regular 2016-17 · B = {int(d.B.iloc[0])} réplicas por equipo.")


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    panel = read("team_season_panel")
    panel = panel[panel.season_type == "regular"].copy()
    fig_trend(panel)
    fig_p1(panel)
    fig_p2()
    fig_networks()
    fig_bootstrap(panel)


if __name__ == "__main__":
    main()
