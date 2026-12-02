"""Genera presentacion/presentacion_autocontenida.html: un único archivo HTML con
CSS, fuentes (base64), D3, GSAP, datos y scripts incrustados. Funciona sin carpeta assets/.

Uso: python scripts/build_standalone.py
"""
from __future__ import annotations

import base64
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "presentacion"
OUT = ROOT / "presentacion_autocontenida.html"


def inline_css(path: Path) -> str:
    css = path.read_text(encoding="utf-8")

    def font(m: re.Match) -> str:
        f = (path.parent / m.group(1)).resolve()
        b64 = base64.b64encode(f.read_bytes()).decode("ascii")
        return f"url(data:font/woff2;base64,{b64})"

    return re.sub(r"url\(([^)]+\.woff2)\)", font, css)


def main() -> None:
    html = (ROOT / "index.html").read_text(encoding="utf-8")

    def css(m: re.Match) -> str:
        return "<style>\n" + inline_css(ROOT / m.group(1)) + "\n</style>"

    def js(m: re.Match) -> str:
        code = (ROOT / m.group(1)).read_text(encoding="utf-8").replace("</script", "<\\/script")
        return "<script>\n" + code + "\n</script>"

    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', css, html)
    html = re.sub(r'<script src="([^"]+)"></script>', js, html)
    assert "assets/" not in re.sub(r"<script>.*?</script>|<style>.*?</style>", "", html, flags=re.S), "quedó una ruta a assets/"
    OUT.write_text(html, encoding="utf-8")
    print(f"{OUT} · {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
