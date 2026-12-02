# Redes de asistencias en la NBA a escala liga (1996-97 → 2024-25)

**Proyecto de Big Data · PySpark**

---

## Resumen

La estadística tradicional mide a los jugadores por separado y oculta cómo se conecta un equipo.
Este proyecto modela cada canasta asistida como una arista dirigida pasador → anotador y estudia la
estructura de esas redes **a escala liga**: 29 temporadas, 16.7 millones de eventos play-by-play
(2.7 GB de CSV) y 36,668 partidos. Construimos un pipeline PySpark en arquitectura medallion
(bronze → silver → gold) que reconstruye, valida y mide decenas de miles de grafos en paralelo.

**Calidad de datos:** los puntos reconstruidos coinciden con el marcador oficial en el **100%** de
los partidos, después de detectar y corregir tres problemas reales de la fuente.

**Hallazgos principales:**

1. Las redes se volvieron **más repartidas**. El creador principal de un equipo pasó de dar el 29%
   de sus asistencias (1996-97) al 20% (2024-25).
2. **Entre equipos**, una red más concentrada se asocia a *más* victorias, pero ese efecto refleja
   sobre todo tener una estrella creadora.
3. **Dentro del mismo equipo-temporada**, concentrar la creación no se asocia a ganar. En cambio,
   **mover el balón y repartir la finalización sí**: +1 DE en la proporción de canastas asistidas
   ≈ +4.2 puntos porcentuales de probabilidad de victoria, con las mismas canastas, los mismos triples
   y el mismo rival.
4. En playoffs el juego se concentra: el **78%** de los equipos concentra más la creación que en
   temporada regular.

---

## 1. Problema y objetivo

Dos jugadores pueden sumar las mismas asistencias y, sin embargo, generar un funcionamiento colectivo
muy distinto. Una red de asistencias captura esa estructura: quién crea, quién finaliza y qué tan
repartido está el ataque.

La idea original comparaba dos equipos (Warriors y Cavaliers 2016-17). Con n = 2 no se puede
concluir nada general. **El reto de datos masivos** es pasar de ese caso anecdótico a un estudio de
toda la liga: reconstruir, validar y medir miles de redes a partir de millones de eventos de calidad
irregular, y analizarlas como un panel.

**Preguntas:**

- **P1 (éxito):** ¿la estructura de la red se asocia al porcentaje de victorias del equipo?
- **P2 (partido):** dentro del mismo equipo-temporada, ¿los partidos con otra estructura se ganan más?
- **P3 (evolución):** ¿cómo cambió la estructura de las redes entre 1996 y 2025?
- **Caso ilustrativo:** Warriors vs. Cavaliers 2016-17, situados dentro de la liga.

**Hipótesis H1:** la concentración del creador principal tiene una asociación negativa con el porcentaje
de victorias.

---

## 2. Datos

| | |
|---|---|
| **Fuente** | Play-by-play de stats.nba.com (`playbyplayv2`), réplica pública `shufinskiy/nba_data` |
| **Cobertura** | 1996-97 → 2024-25, temporada regular y playoffs (58 archivos) |
| **Volumen** | 226 MB comprimidos → 2.7 GB de CSV → **16,699,012 eventos** |
| **Partidos** | 36,668 |
| **Canastas convertidas** | 2,772,776 |
| **Campos clave** | `EVENTMSGTYPE` (1 = canasta, 3 = tiro libre), `PLAYER1_ID` (anotador), `PLAYER2_ID` (asistente), equipos, descripciones, `SCORE` |

**Las V del problema:**

- **Volumen:** ~17 millones de eventos; unos 73,000 grafos equipo-partido y 862 grafos equipo-temporada
  de temporada regular.
- **Variedad:** datos semiestructurados (texto + IDs) con formatos que cambian entre épocas.
- **Veracidad:** el eje del proyecto (sección 4).
- **Velocidad:** la ingesta es incremental por temporada; una temporada nueva se procesa sin rehacer
  el histórico.

stats.nba.com bloquea las peticiones automatizadas, así que se usó la réplica pública como fuente principal.

---

## 3. Arquitectura y pipeline

```
raw (.tar.xz → CSV)                     scripts/download_data.py
   ▼
BRONZE  Parquet particionado por temporada; todas las columnas como string + linaje
   ▼
SILVER  events       eventos tipados y deduplicados
        made_shots   canastas con anotador, asistente validado, puntos y flags de calidad
        team_game    puntos reconstruidos por equipo-partido, rival, victoria, conciliación
   ▼
GOLD    edges_team_game / edges_team_season       aristas dirigidas ponderadas
        metrics_team_game / metrics_team_season   métricas de red por grafo
        team_season_panel                         panel para el análisis
        quality_report                            calidad por temporada
```

- **Tecnología:** PySpark 4.1 (Java 21) en WSL Ubuntu; Parquet particionado por `season_type` y
  `season`; NetworkX para las métricas; statsmodels para los modelos.
- **Paralelismo:** las métricas se calculan con `groupBy(...).applyInPandas(...)`. Cada grupo es un
  grafo independiente, así que el cálculo escala horizontalmente con los ejecutores.
- **Rendimiento** (todo el histórico, 12 núcleos): bronze 57 s · silver 53 s · gold 108 s,
  **~3.5 minutos** en total.
- **Pruebas:** 8 pruebas unitarias (métricas y transformaciones silver con partidos sintéticos).

---

## 4. Calidad de datos

Cada etapa mide la veracidad de los datos, y la prueba central es una **conciliación interna**: los
puntos reconstruidos a partir de los eventos (canastas + tiros libres) deben coincidir con el marcador
oficial de cada partido.

| Indicador | Resultado |
|---|---|
| Partidos cuyos puntos reconstruidos cuadran con el marcador | **36,668 de 36,668 (100%)** |
| Filas duplicadas exactas eliminadas | 707 (todas desde 2014-15) |
| Asistencias con el asistente en otro equipo | 0 |
| Contradicciones entre el texto ("AST") y el ID del asistente | 0 |
| Número de partidos por temporada | Coincide con el calendario (1,189 con 29 equipos; 725 en el cierre patronal de 1998; 1,229 en 2012-13) |

**Problemas reales encontrados y corregidos.** Cada corrección subió la tasa de conciliación:

1. **Tiros libres con descripción incompleta** ("Free Throw 2 of 2", sin "MISS" ni "(N PTS)").
   Contarlos como convertidos descuadraba partidos. Regla correcta: un tiro libre está convertido solo
   si trae "(N PTS)".
2. **Duplicados exactos** con el mismo (`GAME_ID`, `EVENTNUM`). En 2016-17, 50 de los 82 eran canastas:
   sin eliminarlos habrían inflado puntos y asistencias.
3. **Eventos desordenados entre periodos** (por ejemplo, un 83-69 en el 2º cuarto y un 35-21 en el 4º).
   "El último `SCORE`" no siempre era el marcador final. Como el marcador nunca baja, el final es el
   `SCORE` con mayor total. Con esto la conciliación pasó de ~99.3% a 100%.

**Control de cordura:** las cifras reconstruidas coinciden con las oficiales. Por ejemplo, Warriors
2016-17: 2,491 asistencias (30.4 por partido) y récord 67-15.

---

## 5. Metodología

### 5.1 Modelo de red

G = (V, E, W) dirigido y ponderado: hay una arista u → v si u asiste una canasta de v; el peso W es el
número de asistencias (también se guardan los puntos generados). Se construye un grafo por
equipo-partido y otro por equipo-temporada.

| Métrica | Qué mide |
|---|---|
| Proporción del top-1 creador / finalizador | Dependencia de un solo jugador para crear / anotar |
| Gini de creación (salida) / finalización (entrada) | Concentración entre todos los jugadores |
| Entropía normalizada de aristas | Qué tan repartido está el flujo entre conexiones |
| Densidad | Proporción de conexiones posibles que se usan |
| Reciprocidad | Si las asistencias van en ambos sentidos |
| PageRank máximo | Centralidad del nodo dominante |
| Proporción de canastas asistidas | Estilo colectivo |

### 5.2 Modelos estadísticos

- **P3:** mediana y rango intercuartílico de cada métrica por temporada.
- **P1:** 862 equipo-temporadas. Regresión del porcentaje de victorias sobre cada métrica (estandarizada
  dentro de la temporada) con efectos fijos de temporada y errores robustos; también con control por el
  tamaño de la red.
- **P2:** 68,626 equipo-partidos. Modelo de probabilidad lineal: victoria ~ métrica + canastas
  convertidas + triples convertidos + jugadores en la red + porcentaje de victorias del rival (sin
  contar ese partido) + **efectos fijos de equipo-temporada**. Errores agrupados por equipo-temporada.
  Los efectos fijos hacen que cada equipo se compare solo consigo mismo, con la misma plantilla y el
  mismo talento.
- **Robustez:** las mismas redes con solo los cuartos 1–3 (descarta el "garbage time") y un logit
  condicional.
- **Incertidumbre:** bootstrap por partidos (B = 300 por equipo-temporada, 258,600 redes calculadas en
  paralelo).

---

## 6. Resultados

### 6.1 P3: la liga se volvió más repartida

![Figura 1. Evolución de la proporción del creador principal y de las canastas asistidas, 1996-97 → 2024-25 (mediana y percentiles 25–75).](../reports/figures/fig1_tendencia_historica.png)

- La mediana de la proporción del creador principal bajó del **29%** (1996-97) al **20%** (2024-25).
- La proporción de canastas asistidas tiene forma de U: ~61% a finales de los 90, mínimo de ~56%
  hacia 2008 (era del aislamiento) y máximo de ~63% hoy.

### 6.2 P1: entre equipos, la concentración se asocia a ganar

![Figura 2. Concentración del creador principal frente al porcentaje de victorias en 862 equipo-temporadas.](../reports/figures/fig2_p1_concentracion_vs_victorias.png)

Controlando por temporada y por tamaño de la red, +1 DE en la proporción del top-1 creador se asocia
a **+3.4 puntos porcentuales** de victorias. El número de jugadores en la red correlaciona −0.27 con
ganar, porque los equipos malos rotan más jugadores.

**H1 queda refutada.** La explicación más probable es que tener un creador dominante es un indicador de
tener una estrella, es decir, de talento. P2 separa ambos efectos.

### 6.3 P2: dentro del mismo equipo, mover el balón sí, concentrar la creación no

![Figura 3. Efecto de cada métrica sobre la probabilidad de ganar dentro del mismo equipo-temporada (IC 95%).](../reports/figures/fig3_p2_efectos_por_partido.png)

| Métrica (+1 DE sobre la media del propio equipo) | Δ P(ganar) | IC 95% | Cuartos 1–3 |
|---|---|---|---|
| Proporción de canastas asistidas | **+4.2 pp** | (+3.8, +4.6) | +2.3 pp |
| Densidad | **+3.1 pp** | (+2.5, +3.6) | +1.7 pp |
| Reciprocidad | **+1.2 pp** | (+0.8, +1.5) | +0.9 pp |
| Gini de creación | +0.4 pp | (+0.1, +0.8) | +0.4 pp |
| Proporción del top-1 creador | +0.2 pp (n.s.) | (−0.1, +0.6) | +0.3 pp (n.s.) |
| PageRank máximo | −0.4 pp | (−0.7, −0.1) | −0.2 pp (n.s.) |
| Gini de finalización | **−0.8 pp** | (−1.2, −0.5) | −0.6 pp |
| Proporción del top-1 finalizador | **−1.1 pp** | (−1.4, −0.7) | −0.7 pp |
| Entropía de aristas | −1.1 pp | (−1.5, −0.8) | −0.7 pp |

**Lectura:**

- **La concentración de la creación casi no importa dentro del equipo.** El efecto de P1 era de talento,
  no de estructura.
- **Repartir la finalización y mover el balón sí se asocian a ganar**, con las mismas canastas, los
  mismos triples y el mismo rival. El valor del tiro explica solo una parte: sin el control de triples,
  el efecto de las asistidas era +5.0 pp.
- **No es "garbage time":** con las redes de los cuartos 1–3 los signos se mantienen, algo atenuados.

### 6.4 Incertidumbre: las métricas son fiables

Fiabilidad entre equipos de la misma temporada (1 − media(SE²) / varianza):

| Métrica | Fiabilidad |
|---|---|
| Proporción del top-1 creador | 0.95 |
| Entropía de aristas / Gini de creación | 0.93 |
| Densidad | 0.91 |
| Gini de finalización | 0.90 |
| Proporción del top-1 finalizador | 0.89 |
| PageRank máximo | 0.82 |
| Reciprocidad | 0.73 |

Las diferencias entre equipos son señal y no ruido de muestreo. La reciprocidad es la métrica más ruidosa.

### 6.5 Caso ilustrativo: Warriors vs. Cavaliers 2016-17

![Figura 4. Redes de asistencias de Warriors y Cavaliers, temporada regular 2016-17.](../reports/figures/fig4_redes_gsw_cle_2016.png)

![Figura 5. Proporción del creador principal de los 30 equipos de 2016-17 con IC 95% bootstrap.](../reports/figures/fig5_bootstrap_2016.png)

| Métrica | GSW | CLE | Diferencia (IC 95%, B = 2,000) |
|---|---|---|---|
| Proporción del top-1 creador | 21.4% (Green) | 34.8% (James) | **−13.4 pp** (−16.3, −9.3) |
| Gini de creación | 0.57 | 0.64 | **−0.07** (−0.10, −0.01) |
| Entropía de aristas | 0.85 | 0.81 | **+0.04** (+0.01, +0.06) |
| Reciprocidad | 0.89 | 0.83 | **+0.06** (+0.02, +0.16) |
| Proporción del top-1 finalizador | 21.6% | 15.0% | **+6.6 pp** (+3.6, +8.7) |
| Densidad | 0.67 | 0.60 | +0.07 (−0.06, +0.13), n.s. |

GSW repartía la creación (9º equipo más repartido de 30) y CLE dependía de LeBron James (5º más
concentrado). Pero GSW concentraba **más** la finalización, porque sus asistencias convergían en Curry y
Durant. "Red distribuida" no es una sola dimensión: creación y finalización se reparten de forma distinta.

### 6.6 Hallazgos adicionales (exploratorios)

- **En playoffs el juego se concentra en la estrella:** en 453 equipo-temporadas con playoffs, el
  creador principal pasa de dar el 27.1% de las asistencias en temporada regular al 32.2% en playoffs.
  El **78%** de los equipos concentra más.
- **Los equipos más heliocéntricos:**

  | Temporada | Equipo | Creador | Proporción del top-1 | % victorias |
  |---|---|---|---|---|
  | 2008-09 | NOH | Chris Paul | 53.5% | 59.8% |
  | 2007-08 | NOH | Chris Paul | 51.8% | 68.3% |
  | 2016-17 | OKC | Russell Westbrook | 48.8% | 57.3% |
  | 2017-18 | OKC | Russell Westbrook | 46.9% | 58.5% |
  | 2009-10 | PHX | Steve Nash | 46.7% | 65.9% |

- **Duplas con más asistencias** (temporada regular, desde 1996-97): Stockton → Malone (1,572 en solo
  7 temporadas de datos), Parker → Duncan (1,533 en 15), Westbrook → Durant (1,465), Curry → Thompson
  (1,176) y Green → Curry (1,173).

---

## 7. Limitaciones

- **Asociación, no causalidad.** El guion del partido puede invertir la relación: ir ganando puede cambiar
  cómo se juega.
- **Una asistencia no es un pase.** La red solo captura el último pase antes de una canasta; los pases
  completos requieren datos de tracking.
- **Conciliación externa pendiente:** la interna (contra el marcador) está al 100%, pero falta comparar
  las asistencias con el box score oficial partido por partido.
- **El logit condicional** se ejecutó con la especificación inicial (signos coincidentes); no se rehízo
  con los controles finales por su costo (~35 min).
- **Datos desde 1996-97:** las duplas y carreras anteriores aparecen truncadas.
- **Nodos por equipo:** un jugador traspasado a mitad de temporada aparece en dos redes distintas.

---

## 8. Conclusiones

1. **Big Data:** un pipeline PySpark reproducible procesa 29 temporadas (16.7 M de eventos) en ~3.5 minutos
   y calcula decenas de miles de grafos en paralelo, con una conciliación del 100% como garantía de calidad.
2. **La calidad de datos fue el verdadero reto:** tres problemas silenciosos de la fuente habrían sesgado
   puntos y asistencias sin una prueba de conciliación.
3. **Sobre la pregunta original:** que un equipo dependa de un creador estrella se asocia a ganar porque
   indica talento. Pero, con la misma plantilla, **los partidos en que el balón se mueve más y la
   finalización se reparte más se ganan más**. La liga ha ido en esa dirección.

---

## 9. Trabajo futuro

1. **Valor de cada jugador:** usar las ausencias por lesión o descanso para estimar cuántos puntos de
   victoria pierde un equipo sin un jugador y quién absorbe su creación.
2. **"Hero ball" en el clutch:** ¿concentrarse en la estrella en finales apretados (últimos 5 min, ±5 puntos)
   funciona?
3. **Arquetipos de jugador:** agrupar a los jugadores por su rol en la red (creador, finalizador, conector)
   y seguir su evolución (por ejemplo, el auge del pívot creador).
4. **Química de duplas:** ¿las parejas mejoran con los años juntas?
5. **Defensas que rompen redes:** qué defensas reducen la proporción asistida del rival.
6. **Conciliación externa** contra el box score oficial.

---

## 10. Reproducibilidad

Código: repositorio `nba-assist-networks` (ver `README.md`). Desde PowerShell, en la carpeta del repo:

```powershell
wsl -d Ubuntu -- bash scripts/setup_wsl.sh
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/download_data.py --seasons 1996-2024
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/run_pipeline.py
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/first_look.py
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/p2_game_level.py
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/bootstrap.py
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/extra_findings.py
wsl -d Ubuntu -- bash scripts/wsl.sh python scripts/make_figures.py
```

Las tablas de resultados están en `reports/` y las figuras en `reports/figures/`.
