#!/usr/bin/env bash
# Genera docs/informe.pdf a partir de docs/informe.md.
# Requiere pandoc y Google Chrome (o Edge). En Windows, ejecutar desde Git Bash:
#   bash scripts/build_pdf.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# Chrome primero: Edge headless a veces termina sin escribir el PDF.
BROWSER="${BROWSER:-/c/Program Files/Google/Chrome/Application/chrome.exe}"
[ -x "$BROWSER" ] || BROWSER="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP" 2>/dev/null || true' EXIT

# El título y el subtítulo van a la portada (metadatos), no al cuerpo.
sed -n '/^## Resumen/,$p' docs/informe.md > "$TMP/body.md"

pandoc "$TMP/body.md" \
  --standalone --toc --toc-depth=3 --embed-resources \
  --resource-path=docs \
  --css=docs/pdf/informe.css \
  --metadata title="Redes de asistencias en la NBA a escala liga" \
  --metadata subtitle="Un estudio de Big Data con PySpark · 1996-97 → 2024-25" \
  --metadata date="Diciembre de 2026" \
  --metadata lang=es \
  -o docs/pdf/informe.html

to_win() { cygpath -w "$1" 2>/dev/null || echo "$1"; }
HTML_WIN="$(to_win "$PWD/docs/pdf/informe.html")"
PDF_WIN="$(to_win "$PWD/docs/informe.pdf")"

# Perfil temporal: si el navegador del usuario está abierto, compartir perfil falla en silencio.
rm -f docs/informe.pdf
"$BROWSER" --headless=new --disable-gpu --no-pdf-header-footer --no-first-run \
  --user-data-dir="$(to_win "$TMP/profile")" \
  --print-to-pdf="$PDF_WIN" "file:///${HTML_WIN//\\//}"

[ -s docs/informe.pdf ] || { echo "No se generó el PDF" >&2; exit 1; }
echo "PDF generado: docs/informe.pdf"
