# NBA Assist Networks — redes de asistencias a escala liga con PySpark

Reconstruye, valida y mide **decenas de miles de redes de asistencias** (pasador → anotador)
a partir del play-by-play de la NBA 1996-97 → 2024-25, para estudiar si la estructura
de la red se asocia al éxito de los equipos.

- **Informe final:** [docs/informe.md](docs/informe.md) · [PDF](docs/informe.pdf) (regenerar con `bash scripts/build_pdf.sh`)
- Propuesta y bitácora de decisiones: [docs/propuesta.md](docs/propuesta.md)

## Arquitectura

```
raw (.tar.xz → CSV)            scripts/download_data.py
  ▼
bronze/pbp                     CSV → Parquet (todo string) + linaje       nba_graphs/bronze.py
  ▼
silver/events                  tipado + dedupe (game_id, eventnum)       nba_graphs/silver.py
silver/made_shots              asistente validado + flags de calidad
silver/team_game               puntos reconstruidos, rival, victoria, conciliación con SCORE
  ▼
gold/quality_report            calidad por temporada (+ reports/quality_report.csv)   nba_graphs/quality.py
gold/edges_team_{game,season}  aristas dirigidas ponderadas                            nba_graphs/gold.py
gold/metrics_team_{game,season} métricas de red (applyInPandas + NetworkX)            nba_graphs/metrics.py
gold/team_season_panel         panel para el análisis de éxito
```

Todas las tablas se particionan por `season_type` (`regular` / `playoffs`) y `season`
(año de inicio: `2016` = 2016-17).

## Ejecutar en Google Colab (recomendado)

Abre [notebooks/01_pipeline_colab.ipynb](notebooks/01_pipeline_colab.ipynb) en Colab. El notebook:

1. clona el repo e instala las dependencias;
2. descarga las temporadas elegidas;
3. ejecuta bronze → silver → quality → gold;
4. muestra el reporte de calidad y el caso GSW vs. CLE 2016-17.

## Ejecutar en Windows con WSL (probado)

Spark en Windows nativo necesita `winutils.exe` para escribir Parquet; en WSL no.
Desde PowerShell, en la carpeta del repo:

```powershell
wsl -d Ubuntu -- bash scripts/setup_wsl.sh
```

Esto instala, sin `sudo`, Java 21 en `~/opt/jdk-21` y un venv en `~/venvs/nba`. Luego:

```powershell
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/download_data.py --seasons 2016
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/run_pipeline.py --seasons 2016
wsl -d Ubuntu -- bash scripts/wsl.sh python -m pytest -q
```

`scripts/wsl.sh` fija `JAVA_HOME`, activa el venv y guarda los datos en `~/nba-data`
(disco Linux, mucho más rápido que `/mnt/c`). Referencia 2016-17 (regular + playoffs,
~600k eventos): el pipeline completo tarda ~50 s en 12 núcleos.

### Análisis (después del pipeline)

```powershell
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/first_look.py        # P1 y P3 (segundos)
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/p2_game_level.py     # P2 (~2 min; --clogit añade ~35 min)
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/bootstrap.py         # bootstrap B=300 (~45 min)
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/make_figures.py      # figuras en reports/figures/
```

## Ejecutar en Linux / macOS

Requisitos: Python 3.10+ y **Java 17 o 21** (Spark/Hadoop no funcionan con Java 24).

```bash
pip install -r requirements.txt
python scripts/download_data.py --seasons 2016          # una temporada para probar
python scripts/run_pipeline.py --seasons 2016
python scripts/download_data.py --seasons 1996-2024     # histórico completo
python scripts/run_pipeline.py
pytest -q
```

Variables útiles: `NBA_DATA_DIR` (raíz de datos), `SPARK_DRIVER_MEMORY`, `SPARK_MASTER`.

## Fuente de datos

Play-by-play de stats.nba.com (`playbyplayv2`) replicado públicamente en
[shufinskiy/nba_data](https://github.com/shufinskiy/nba_data).
Campos clave: `EVENTMSGTYPE = 1` (canasta convertida), `PLAYER1_ID` (anotador),
`PLAYER2_ID` (asistente).

## Estructura

```
docs/        propuesta y notas metodológicas
notebooks/   pipeline en Colab y análisis
scripts/     descarga y orquestación
src/nba_graphs/  código del pipeline
tests/       pruebas unitarias (métricas y silver con datos sintéticos)
reports/     salidas pequeñas versionables (reporte de calidad)
data/        datos generados (ignorado por git)
```
