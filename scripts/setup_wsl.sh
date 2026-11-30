#!/usr/bin/env bash
# Instala, sin sudo, Java 21 (Adoptium) en ~/opt/jdk-21 y un venv con las dependencias en ~/venvs/nba.
# Uso: wsl -d Ubuntu -- bash scripts/setup_wsl.sh
set -e
cd "$(dirname "$0")/.."
mkdir -p ~/opt ~/venvs
if [ ! -x ~/opt/jdk-21/bin/java ]; then
  echo "== Descargando Temurin 21 (Adoptium API oficial)"
  curl -fsSL -o /tmp/jdk21.tar.gz "https://api.adoptium.net/v3/binary/latest/21/ga/linux/x64/jdk/hotspot/normal/eclipse"
  mkdir -p ~/opt/jdk-21 && tar -xzf /tmp/jdk21.tar.gz -C ~/opt/jdk-21 --strip-components=1 && rm /tmp/jdk21.tar.gz
fi
~/opt/jdk-21/bin/java -version 2>&1 | head -1
if [ ! -x ~/venvs/nba/bin/pip ]; then
  echo "== Creando venv + pip (bootstrap.pypa.io)"
  python3 -m venv --without-pip ~/venvs/nba
  curl -fsSL -o /tmp/get-pip.py https://bootstrap.pypa.io/get-pip.py
  ~/venvs/nba/bin/python /tmp/get-pip.py -q && rm /tmp/get-pip.py
fi
echo "== Instalando dependencias"
~/venvs/nba/bin/pip install -q -r requirements.txt
~/venvs/nba/bin/python -c "import pyspark, pyarrow, networkx, pandas; print('pyspark', pyspark.__version__, '| pyarrow', pyarrow.__version__, '| nx', networkx.__version__)"
