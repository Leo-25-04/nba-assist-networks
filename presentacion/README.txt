¿QUIÉN REPARTE EL JUEGO? — Redes de asistencias NBA 1996–2025
Presentación HTML · funciona sin internet, sin servidor y sin instalar nada
======================================================================

CÓMO ABRIRLA
------------
Opción A (recomendada para llevar en USB o correo):
  Doble clic en  presentacion_autocontenida.html
  Es UN solo archivo: trae dentro fuentes, gráficos, datos y librerías.
  Se puede copiar solo, sin ninguna carpeta.

Opción B (carpeta completa):
  Doble clic en  index.html
  Copia SIEMPRE la carpeta "presentacion" entera (index.html + assets/).

Navegadores probados: Google Chrome y Microsoft Edge (Windows).
No necesita Python, Node, servidor local ni conexión a internet.
Al abrir, pulsa F (o el botón de pantalla completa, abajo a la derecha).

CONTROLES
---------
  →  ↓  Espacio  Enter  AvPág    siguiente paso / diapositiva
  ←  ↑  Retroceso  RePág         anterior
  Inicio / Fin                   primera / última diapositiva
  F                              pantalla completa (Esc para salir;
                                 se conserva la diapositiva actual)
  N                              notas del orador (abrir / cerrar)
  Clic en los botones inferiores (aparecen al mover el ratón)
  Deslizar en pantallas táctiles
  Los presentadores de mano (clickers) funcionan: envían AvPág/RePág.

Ir directo a una diapositiva: añadir #7 al final de la dirección
(ej.: index.html#7). #3.2 abre la diapositiva 3 en su paso 2.

PROYECTORES Y RESOLUCIONES
--------------------------
El lienzo es 1920×1080 (16:9) y se escala solo a cualquier pantalla
(probado en 1920×1080 y 1366×768). En proyectores 4:3 aparecen
franjas negras arriba y abajo; nada se recorta.
Si el equipo es lento o se prefiere sin animaciones, abrir con
?static al final (ej.: index.html?static). También se respeta la
opción de Windows "Mostrar animaciones" desactivada.

ESTRUCTURA
----------
presentacion/
  index.html                        la presentación
  presentacion_autocontenida.html   versión de un solo archivo
  README.txt                        este archivo
  assets/
    css/deck.css                    diseño
    css/fonts.css                   declaración de fuentes locales
    fonts/*.woff2                   Newsreader, Instrument Sans, IBM Plex Mono
    js/data.js                      datos reales del proyecto (generado)
    js/charts.js                    gráficos y animaciones de cada diapositiva
    js/engine.js                    navegación, pantalla completa, notas
    js/vendor/d3.min.js             D3 7.9.0
    js/vendor/gsap.min.js           GSAP 3.12.5
  images/                           (vacía: todos los gráficos son vectoriales)

Todas las rutas son relativas. No hay CDN ni llamadas a internet.

REGENERAR (solo si cambian los resultados del proyecto)
-------------------------------------------------------
Desde la raíz del repositorio:
  python scripts/build_presentation_data.py   -> assets/js/data.js
  python scripts/build_standalone.py          -> presentacion_autocontenida.html
Los datos salen de reports/*.csv, reports/extra_findings.txt y
reports/deck_data.json (scripts/deck_data.py).

LICENCIAS
---------
Fuentes Newsreader, Instrument Sans e IBM Plex Mono: SIL Open Font License 1.1.
D3: licencia ISC (Mike Bostock). GSAP: licencia estándar "no charge" de GreenSock.
Datos: play-by-play público de stats.nba.com (réplica shufinskiy/nba_data).
