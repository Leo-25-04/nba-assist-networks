"""Descarga y extrae el play-by-play de la réplica pública shufinskiy/nba_data.

Uso:
    python scripts/download_data.py --seasons 2016            # una temporada (regular + playoffs)
    python scripts/download_data.py --seasons 1996-2024       # todo el histórico (~220 MB + playoffs)
    python scripts/download_data.py --seasons 2016 --no-playoffs
"""
from __future__ import annotations

import argparse
import sys
import tarfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_graphs.config import ARCHIVE_DIR, CSV_DIR, SOURCE_URL  # noqa: E402


def parse_seasons(spec: str) -> list[int]:
    seasons: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            seasons.extend(range(int(a), int(b) + 1))
        else:
            seasons.append(int(part))
    return sorted(set(seasons))


def download(name: str, force: bool = False) -> Path:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    dest = ARCHIVE_DIR / f"{name}.tar.xz"
    if dest.exists() and not force:
        print(f"  ya existe {dest.name}")
        return dest
    url = SOURCE_URL.format(name=name)
    print(f"  descargando {url}")
    tmp = dest.with_suffix(".part")
    urllib.request.urlretrieve(url, tmp)
    tmp.replace(dest)
    return dest


def extract(archive: Path, name: str) -> Path:
    out = CSV_DIR / name
    if out.exists() and any(out.glob("*.csv")):
        print(f"  ya extraído {name}")
        return out
    out.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:xz") as tar:
        members = [m for m in tar.getmembers() if m.isfile() and m.name.endswith(".csv")]
        for m in members:
            m.name = Path(m.name).name  # aplanar rutas: evita path traversal
        try:
            tar.extractall(out, members=members, filter="data")
        except TypeError:  # Python sin parámetro filter
            tar.extractall(out, members=members)
    print(f"  extraído en {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", required=True, help="ej. 2016 | 2010-2024 | 1996,2016")
    ap.add_argument("--no-playoffs", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    for season in parse_seasons(args.seasons):
        names = [f"nbastats_{season}"] + ([] if args.no_playoffs else [f"nbastats_po_{season}"])
        for name in names:
            print(name)
            extract(download(name, args.force), name)


if __name__ == "__main__":
    main()
