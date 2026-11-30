# NBA Assist Networks — redes de asistencias a escala liga con PySpark

Reconstruye, valida y mide **decenas de miles de redes de asistencias** (pasador → anotador)
a partir del play-by-play de la NBA 1996-97 → 2024-25, para estudiar si la estructura
de la red se asocia al éxito de los equipos.

La propuesta completa está en [docs/propuesta.md](docs/propuesta.md).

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

## Ejecutar en local

Requisitos: Python 3.10+, **Java 17 o 21** (Spark/Hadoop no funcionan con Java 24).
En Windows además hace falta `winutils.exe` + `HADOOP_HOME` para escribir Parquet,
o usar WSL/Docker.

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
