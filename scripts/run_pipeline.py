"""Ejecuta el pipeline completo o por capas.

Uso:
    python scripts/run_pipeline.py --seasons 2016
    python scripts/run_pipeline.py --seasons 1996-2024 --layers bronze,silver,quality
    python scripts/run_pipeline.py --layers gold          # todas las temporadas ya procesadas
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from download_data import parse_seasons  # noqa: E402
from nba_graphs.bronze import build_bronze  # noqa: E402
from nba_graphs.gold import build_gold  # noqa: E402
from nba_graphs.quality import write_quality_report  # noqa: E402
from nba_graphs.silver import build_silver  # noqa: E402
from nba_graphs.spark_session import get_spark  # noqa: E402

LAYERS = ["bronze", "silver", "quality", "gold"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", help="ej. 2016 | 2010-2024. Por defecto: todas las disponibles")
    ap.add_argument("--layers", default=",".join(LAYERS))
    args = ap.parse_args()

    seasons = parse_seasons(args.seasons) if args.seasons else None
    layers = [x.strip() for x in args.layers.split(",")]
    spark = get_spark()
    steps = {
        "bronze": lambda: build_bronze(spark, seasons),
        "silver": lambda: build_silver(spark, seasons),
        "quality": lambda: write_quality_report(spark, seasons).show(60, truncate=False),
        "gold": lambda: build_gold(spark, seasons),
    }
    for layer in LAYERS:
        if layer in layers:
            t0 = time.time()
            print(f"== {layer} ==")
            steps[layer]()
            print(f"   {layer}: {time.time() - t0:.1f} s")
    spark.stop()


if __name__ == "__main__":
    main()
