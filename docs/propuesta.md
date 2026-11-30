# Propuesta: redes de asistencias NBA a escala liga (1996–2025)

## 1. Problema

La estadística tradicional (box score) mide a los jugadores por separado y oculta
**cómo se conecta** un equipo. Una red de asistencias (pasador → anotador) captura esa
estructura, pero analizar **un solo equipo o una sola temporada** no permite concluir
nada general (n = 2).

El reto de datos masivos es pasar de un caso anecdótico a un **estudio a escala liga**:
reconstruir, validar y medir **decenas de miles de redes** a partir de millones de eventos
play-by-play de baja calidad y heterogéneos entre épocas.

## 2. Preguntas de investigación

1. **P1 — Éxito:** ¿la estructura de la red de asistencias (concentración, entropía,
   densidad, reciprocidad) está asociada al rendimiento del equipo (porcentaje de victorias,
   margen de puntos) a nivel equipo-temporada?
2. **P2 — Partido:** dentro de un mismo equipo, ¿los partidos con red más distribuida se
   asocian a una mayor probabilidad de ganar?
3. **P3 — Evolución:** ¿cómo cambió la estructura de las redes entre 1996 y 2025
   (por ejemplo, antes y después de la "era del triple", ~2014)?
4. **Caso ilustrativo:** Warriors vs. Cavaliers 2016–17, situados dentro de la distribución
   de toda la liga.

**Hipótesis H1 (refutable):** la concentración del creador principal (proporción de asistencias
del top-1) tiene una asociación negativa con el porcentaje de victorias, controlando por
temporada.

## 3. Datos

| Fuente | Contenido | Uso |
|---|---|---|
| `shufinskiy/nba_data` (GitHub, réplica pública de stats.nba.com `playbyplayv2`) | Play-by-play 1996-97 → 2024-25, temporada regular y playoffs | Fuente principal (bronze) |
| Box score oficial (Kaggle `wyattowalsh/basketball` o `nba_api`) | Asistencias y puntos por equipo y partido | Conciliación externa (opcional) |

Campos clave: `GAME_ID`, `EVENTNUM`, `EVENTMSGTYPE` (1 = canasta convertida,
3 = tiro libre), `PLAYER1_ID` (anotador), `PLAYER2_ID` (asistente), `PLAYER*_TEAM_ID`,
descripciones de texto y `SCORE`.

### Las V del problema

- **Volumen:** ~29 temporadas × ~1,230 partidos × ~450 eventos ≈ **15–17 millones de eventos**
  (se verifica en la ingesta). Salen ~70,000 redes equipo-partido y ~870 redes equipo-temporada.
- **Variedad:** play-by-play semiestructurado (texto + IDs) + box score + metadatos de equipos;
  formatos que cambian entre épocas.
- **Veracidad (eje central):** asistentes faltantes en temporadas antiguas, eventos duplicados,
  asistencias entre equipos distintos (errores), descripciones que contradicen los IDs, equipos
  reubicados (SEA → OKC, NJN → BKN, VAN → MEM, CHH → NOH...).
- **Velocidad (extensión):** la ingesta es incremental por temporada; una temporada en curso
  se puede reprocesar sin rehacer el histórico.

## 4. Arquitectura (PySpark, medallion)

```
raw (.tar.xz → CSV)
   │  scripts/download_data.py
   ▼
BRONZE  Parquet particionado por season; columnas originales como string
   │    + metadatos de linaje (_source_file, _ingested_at)
   ▼
SILVER  events          eventos tipados y deduplicados
        made_shots      canastas con anotador, asistente validado, puntos y flags de calidad
        team_game       puntos por equipo-partido, rival, victoria
   ▼
GOLD    edges_team_game / edges_team_season   aristas dirigidas ponderadas
        metrics_team_game / metrics_team_season   métricas de red (applyInPandas + NetworkX)
        team_season_panel   panel para modelar éxito
        quality_report       calidad por temporada
```

El cálculo de métricas es **paralelo por grafo**: `groupBy(season, team_id, game_id)
.applyInPandas(...)`. Cada grupo construye su grafo con NetworkX, sin dependencias entre
grupos, así que escala horizontalmente.

## 5. Modelo y métricas

G = (V, E, W) dirigido: arista u → v si u asiste una canasta de v; W = número de asistencias
(se guardan también los puntos generados).

| Métrica | Qué responde |
|---|---|
| Densidad | ¿Cuántas de las conexiones posibles se usan? |
| Reciprocidad | ¿Las asistencias van en ambos sentidos? |
| Gini de fuerza de salida | ¿La creación está concentrada en pocos jugadores? |
| Gini de fuerza de entrada | ¿La finalización está concentrada? |
| Entropía normalizada de aristas | ¿Qué tan repartido está el flujo entre conexiones? |
| Proporción del top-1 creador y del top-1 finalizador | Dependencia de una estrella |
| PageRank máximo (ponderado) | Centralidad del nodo dominante |
| Proporción de canastas asistidas | Estilo de juego colectivo |

## 6. Calidad de datos (entregable propio)

Por temporada y tipo de temporada:

- Eventos duplicados (`GAME_ID`, `EVENTNUM`).
- Canastas sin equipo del anotador.
- Asistencias con el asistente en otro equipo (se descartan).
- Incoherencia texto/ID: la descripción dice "AST" pero no hay `PLAYER2_ID`, o al revés.
- **Conciliación interna:** los puntos reconstruidos (canastas + tiros libres) deben coincidir
  con el marcador final (`SCORE`) de cada partido. Se reporta el porcentaje de partidos que cuadran.
- **Conciliación externa (opcional):** asistencias reconstruidas vs. asistencias del box score oficial.

### Primeros hallazgos (temporada 2016-17, validación inicial)

| Indicador | Regular | Playoffs |
|---|---|---|
| Eventos crudos | 567,447 | 36,148 |
| Partidos | 1,230 | 79 |
| Filas duplicadas exactas eliminadas | 82 (50 son canastas) | 6 |
| Canastas convertidas | 96,061 | 6,086 |
| Proporción de canastas asistidas | 57.9% | 57.5% |
| Partidos cuyo marcador reconstruido cuadra con `SCORE` | 99.92% | 100% |

- **TL con descripción incompleta:** algunos tiros libres llegan como "Free Throw 2 of 2", sin "MISS"
  ni "(N PTS)". Si se cuentan como convertidos, 9 partidos dejan de cuadrar. La regla correcta es
  que un TL está convertido solo si trae "(N PTS)".
- **`SCORE` no siempre es fiable:** en 0021600525 (TOR-SAS) el último `SCORE` no coincide con los
  eventos. Por eso la reconstrucción desde los eventos es la fuente principal y `SCORE` sirve como control.
- **Control de cordura:** las asistencias y los récords reconstruidos coinciden con los oficiales
  (GSW: 2,491 asistencias = 30.4 por partido; 67-15).

## 7. Análisis

- **P1:** correlaciones y regresión del porcentaje de victorias sobre las métricas, con efectos
  fijos de temporada.
- **P2:** regresión logística de la victoria por partido, con efectos fijos de equipo-temporada.
- **P3:** series temporales de la mediana de las métricas por temporada.
- **Incertidumbre:** bootstrap por partidos para obtener intervalos de confianza de las métricas
  de equipo-temporada.
- **Límite:** son asociaciones, no causalidad. Una asistencia no captura todos los pases.

## 8. Plan de trabajo (4 días)

| Día | Objetivo | Entregable |
|---|---|---|
| 1 | Descarga + bronze + silver de todas las temporadas | Parquet bronze/silver, `quality_report` |
| 2 | Gold: aristas + métricas por grafo + panel | Tablas gold, validación del caso GSW/CLE |
| 3 | Análisis P1–P3 + bootstrap | Notebook de análisis con gráficas |
| 4 | Informe + presentación + limpieza del repo | Documento final, diapositivas |

## 9. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| stats.nba.com bloquea o limita las peticiones | Se usa la réplica pública en GitHub como fuente principal |
| Java/Hadoop en Windows (Spark necesita Java 17/21 y `winutils`) | Ejecutar en Google Colab o Docker; código idéntico |
| Asistentes faltantes en temporadas antiguas | Medir la cobertura por temporada; excluir temporadas bajo un umbral |
| Grafos de partido muy pequeños | Mínimo de canastas asistidas por grafo; las métricas a nivel temporada son las principales |
| Traspasos a mitad de temporada | Los nodos son jugador × equipo; la red es del equipo, no del jugador |
