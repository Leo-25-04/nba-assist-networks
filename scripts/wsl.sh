#!/usr/bin/env bash
# Ejecuta un comando del proyecto en WSL con Java 21 y el venv del proyecto.
#
# Uso (desde PowerShell, en la carpeta del repo):
#   wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/run_pipeline.py --seasons 2016
#   wsl -d Ubuntu -- bash scripts/wsl.sh pytest -q
#
# Variables opcionales: JAVA_HOME (por defecto ~/opt/jdk-21), VENV (por defecto ~/venvs/nba),
# NBA_DATA_DIR (por defecto ~/nba-data: disco Linux, mucho más rápido que /mnt/c).
set -euo pipefail
cd "$(dirname "$0")/.."

export JAVA_HOME="${JAVA_HOME:-$HOME/opt/jdk-21}"
export PATH="$JAVA_HOME/bin:${VENV:-$HOME/venvs/nba}/bin:$PATH"
export NBA_DATA_DIR="${NBA_DATA_DIR:-$HOME/nba-data}"
export PYSPARK_PYTHON="$(command -v python)"

if [ ! -x "$JAVA_HOME/bin/java" ]; then
  echo "No hay Java en $JAVA_HOME. Ver README → 'Ejecutar en WSL'." >&2
  exit 1
fi
exec "$@"
