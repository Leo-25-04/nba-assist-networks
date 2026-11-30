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

### Resultados de calidad: histórico completo 1996-97 → 2024-25

| Indicador | Valor |
|---|---|
| Fuentes procesadas | 58 (29 temporadas regulares + 29 de playoffs) |
| Volumen crudo | 2.7 GB de CSV; 16,699,012 eventos |
| Partidos | 36,668 (el número cuadra con el calendario: 1,189 con 29 equipos, 725 en el cierre de 1998, 1,229 en 2012-13) |
| Canastas convertidas | 2,772,776 |
| Filas duplicadas exactas eliminadas | 707, todas desde 2014-15 (en 2016-17, 50 de las 82 son canastas) |
| Asistencias entre equipos distintos / contradicciones texto-ID | 0 / 0 |
| **Partidos cuyos puntos reconstruidos cuadran con el marcador oficial** | **36,668 de 36,668 (100%)** |
| Tiempo del pipeline completo (WSL, 12 núcleos) | ~3.5 min (bronze 57 s, silver 53 s, gold 108 s) |

Problemas encontrados y cómo se resolvieron (cada uno subió la conciliación):

1. **TL con descripción incompleta:** algunos tiros libres llegan como "Free Throw 2 of 2", sin "MISS"
   ni "(N PTS)". Un TL cuenta como convertido solo si trae "(N PTS)".
2. **Duplicados exactos** con el mismo (`GAME_ID`, `EVENTNUM`): sin eliminarlos inflan puntos y asistencias.
3. **Eventos desordenados entre periodos** (p. ej. 0049600063): "el último `SCORE`" no es el marcador
   final. Como el marcador nunca baja, el final es el `SCORE` con mayor total. Con esto la
   conciliación pasó de ~99.3% a 100%.

**Control de cordura:** las asistencias y los récords reconstruidos coinciden con los oficiales
(GSW 2016-17: 2,491 asistencias = 30.4 por partido; 67-15).

### Primer vistazo exploratorio (`scripts/first_look.py`)

- **P3 (tendencia):** la mediana de la proporción del creador principal bajó de ~0.29 (1996) a ~0.20
  (2024), y la proporción de canastas asistidas subió a ~63% en 2023-24. Las redes son hoy más repartidas.
- **P1 (preliminar, n = 862 equipo-temporadas, efectos fijos de temporada):** la concentración se
  asocia **positivamente** con ganar (+1 DE en la proporción del top-1 ≈ +3.4 puntos de porcentaje
  de victorias, controlando por el tamaño de la red). **H1 se refuta en esta primera lectura.**
- **Sesgo a tratar:** tener un creador dominante es un indicador de tener una estrella (talento).
  P2 lo controla comparando partidos del mismo equipo en la misma temporada, con la misma plantilla.

### P2: nivel partido, dentro del mismo equipo-temporada (`scripts/p2_game_level.py`)

**Diseño:** 68,626 equipo-partidos de temporada regular (862 equipo-temporadas con ≥ 20 partidos).
Modelo de probabilidad lineal: victoria ~ z(métrica) + canastas convertidas + triples convertidos
+ jugadores en la red + porcentaje de victorias del rival (sin contar este partido)
+ **EF de equipo-temporada**. Errores agrupados por equipo-temporada. Las métricas se estandarizan
dentro de cada equipo-temporada.

| Métrica (+1 DE sobre la media del propio equipo) | Sin control de triples | **Con control de triples** | Cuartos 1–3 (con triples) |
|---|---|---|---|
| Proporción del top-1 creador | +0.1 pp (n.s.) | **+0.2 pp (n.s.)** | +0.3 pp (n.s.) |
| Gini de creación (salida) | +0.2 pp (n.s.) | **+0.4 pp (p = 0.02)** | +0.4 pp (p = 0.04) |
| Proporción del top-1 finalizador | −1.4 pp | **−1.1 pp** | −0.7 pp |
| Gini de finalización (entrada) | −1.2 pp | **−0.8 pp** | −0.6 pp |
| Proporción de canastas asistidas | +5.0 pp | **+4.2 pp** | +2.3 pp |
| Densidad | +4.2 pp | **+3.1 pp** | +1.7 pp |
| Reciprocidad | +1.7 pp | **+1.2 pp** | +0.9 pp |
| Entropía de aristas | −1.2 pp | **−1.1 pp** | −0.7 pp |

La columna "con control de triples" es la especificación principal. Salvo donde se indica,
p < 0.001. Intervalos y efecto sobre el margen en `reports/p2_game_level.csv`.

**Lectura:**
1. **La concentración del creador casi no importa dentro del equipo** (≤ 0.4 pp, en el límite de la
   significancia). El efecto positivo de P1 refleja diferencias *entre* equipos (tener una estrella
   creadora), no un efecto de la estructura.
2. **Repartir la finalización y mover el balón sí se asocian a ganar**, con las mismas canastas,
   los mismos triples y el mismo rival. El valor del tiro explica solo una parte (asistidas: 5.0 → 4.2 pp).
3. **No es "garbage time":** con las redes de los cuartos 1–3 los signos se mantienen, algo atenuados.
4. **Robustez:** un logit condicional (`--clogit`, ~35 min) da los mismos signos en la especificación inicial.

**Errores de diseño corregidos:** la primera versión controlaba por asistencias totales. Con ese control,
más proporción asistida implica mecánicamente menos canastas y el coeficiente salía en −14 pp (artefacto).
El control correcto es el número de canastas convertidas.

**Limitaciones:**
- **Causalidad inversa por el guion del partido:** ir ganando puede cambiar cómo se juega. Son
  asociaciones, no efectos causales.

### Incertidumbre: bootstrap por partidos (`scripts/bootstrap.py`)

Para cada una de las 862 equipo-temporadas se remuestrean sus partidos con reemplazo (B = 300)
y se recalculan las métricas: **258,600 redes**, calculadas en paralelo con `applyInPandas`.

**Fiabilidad** de cada métrica (qué parte de las diferencias entre equipos de una misma temporada
es señal y no ruido de muestreo: 1 − media(SE²) / var):

| Métrica | Fiabilidad |
|---|---|
| Proporción del top-1 creador | 0.95 |
| Entropía de aristas / Gini de creación | 0.93 |
| Densidad | 0.91 |
| Gini de finalización | 0.90 |
| Proporción del top-1 finalizador | 0.89 |
| PageRank máximo | 0.82 |
| Reciprocidad | 0.73 |

Las diferencias entre equipos son señal, no ruido. La reciprocidad es la métrica más ruidosa.

### Caso ilustrativo: Warriors vs. Cavaliers 2016-17 (B = 2,000)

| Métrica | GSW | CLE | Diferencia (IC 95%) |
|---|---|---|---|
| Proporción del top-1 creador | 21.4% | 34.8% | **−13.4 pp** (−16.3, −9.3) |
| Gini de creación | 0.57 | 0.64 | **−0.07** (−0.10, −0.01) |
| Entropía de aristas | 0.85 | 0.81 | **+0.04** (+0.01, +0.06) |
| Reciprocidad | 0.89 | 0.83 | **+0.06** (+0.02, +0.16) |
| Proporción del top-1 finalizador | 21.6% | 15.0% | **+6.6 pp** (+3.6, +8.7) |
| Densidad | 0.67 | 0.60 | +0.07 (−0.06, +0.13), n.s. |

**Lectura:** la creación de GSW estaba repartida (Green 21%; GSW es el 9º equipo más repartido
de 30) y la de CLE dependía de LeBron James (35%; 5º más concentrado). Pero GSW concentraba
*más* la finalización: las asistencias convergían en Curry y Durant. "Distribuido" no es una sola
dimensión, porque creación y finalización se reparten de forma distinta.

### Figuras (`scripts/make_figures.py` → `reports/figures/`)

1. `fig1_tendencia_historica.png`: P3, evolución 1996–2025 (mediana y rango intercuartílico).
2. `fig2_p1_concentracion_vs_victorias.png`: P1, 862 equipo-temporadas con GSW/CLE destacados.
3. `fig3_p2_efectos_por_partido.png`: P2, efectos con IC 95% (partido completo vs. cuartos 1–3).
4. `fig4_redes_gsw_cle_2016.png`: las dos redes del caso ilustrativo.
5. `fig5_bootstrap_2016.png`: los 30 equipos de 2016-17 con IC bootstrap.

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
