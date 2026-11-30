"""Rutas y constantes del proyecto.

La raíz de datos se puede cambiar con la variable de entorno NBA_DATA_DIR
(por ejemplo, una carpeta de Google Drive montada en Colab).
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("NBA_DATA_DIR", PROJECT_ROOT / "data"))

RAW_DIR = DATA_DIR / "raw"
ARCHIVE_DIR = RAW_DIR / "archives"
CSV_DIR = RAW_DIR / "csv"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
REPORTS_DIR = PROJECT_ROOT / "reports"

# Réplica pública del play-by-play de stats.nba.com (playbyplayv2).
# nbastats_<año> = temporada regular que empieza ese año; nbastats_po_<año> = playoffs.
SOURCE_URL = "https://github.com/shufinskiy/nba_data/raw/main/datasets/{name}.tar.xz"
FIRST_SEASON = 1996
LAST_SEASON = 2024

# Códigos de EVENTMSGTYPE (stats.nba.com).
EVT_MADE_FG = 1
EVT_MISSED_FG = 2
EVT_FREE_THROW = 3

# Umbrales de análisis.
MIN_ASSISTS_GAME_GRAPH = 5  # grafos de partido con menos asistencias se marcan como no fiables


def season_label(start_year: int) -> str:
    """2016 -> '2016-17'."""
    return f"{start_year}-{str(start_year + 1)[-2:]}"
