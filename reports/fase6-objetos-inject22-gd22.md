# Fase 6: colocar objetos (pinchos girados y esferas de pinchos), GD 2.2

Objetivo: verificar en GD 2.2 lo necesario para generar formas con la app (primer caso: una
«esfera de pinchos»): el ID del pincho (8) y la clave de giro (6). Hasta verificarlo, nada de
esto entra en la app.

## Estado antes de inject22

Tras la prueba del modo sencillo, el usuario jugó y GD guardó (21:42). Evidencia (solo lectura):
`output/gd22-despues-app-sencillo/` (`CCLocalLevels.dat` `426db352…`, `CCLocalLevels2.dat`
`26c0c288…` = copia validada de la app). Frente a lo que escribió la app, GD solo cambió datos
de partida (`k18`, y `k36` en k_30) de cuatro niveles «Unnamed 0» (k_30, k_35, k_36, k_51);
sus objetos (`k4`) son idénticos.

## inject22 (instalado 2026-12-10)

Script: `reports/scripts/build_inject22.py`. Base: la evidencia anterior. Nivel: **k_51 «Unnamed 0»**
(el del ejemplo importado con la app; sus 61 objetos no cambian). Se añaden 37 objetos por encima
(y ≥ 500; lo existente ocupa x 45–2145, y 15–315):

| Parte | Dónde | Qué |
|---|---|---|
| Referencia de giro | x 705, 795, 885, 975 · y 525; números encima (y 585); «GIRO» en (840, 630) | pinchos con `6` = 0, 90, 180, 270 |
| Esfera A | centro (330, 660), etiqueta «A» en (330, 780) | bloque (id 1) + 16 pinchos a radio 75 |
| Esfera B | centro (540, 660), etiqueta «B» en (540, 735) | bloque + 8 pinchos a radio 30 |

Hipótesis que se prueban: pincho = id 8, apunta hacia arriba sin girar; `6` = grados, positivo =
sentido horario. Con eso, un pincho en el ángulo θ (desde +x, antihorario) lleva `6 = 90 − θ`
para apuntar hacia fuera.

Archivo: `output/CCLocalLevels_22_inject22.dat` (`de351012…`), copiado a `CCLocalLevels.dat` y
`CCLocalLevels2.dat` con GD cerrado; antes se comprobó que el guardado = evidencia anterior.

Qué mirar (en el editor basta: son objetos estáticos):
1. Referencia: ¿0 hacia arriba, 90 hacia la derecha, 180 hacia abajo, 270 hacia la izquierda?
   (Si 90 apunta a la izquierda, el giro positivo es antihorario.)
2. Esferas A y B: ¿todas las puntas hacia fuera?

Observado (mensajes del usuario): pendiente.

Usuario (22:4x): «que unnamed 0 has tocado? hazlo mejor en inject7». Error mío: elegí el nivel sin
preguntar (k_51 es el «Unnamed 0» que el usuario eligió en la app, antes vacío). GD estaba abierto.
Plan (inject22b): al cerrar GD, guardar evidencia, devolver k_51 a su estado de
`output/gd22-despues-app-sencillo/` (61 objetos) y poner las mismas piezas en INJECT7 (k_0),
x 300–1000, y ≥ 500 (sus objetos llegan a y 315).

Evidencia tras inject22: `output/gd22-despues-inject22/` (`3f285bfa…`): objetos sin cambios; GD
solo subió `k18` en k_0, k_51, k_61 y k_62.

## inject22b (instalado 2026-12-10)

Script: `reports/scripts/build_inject22b.py`. Base: `output/gd22-despues-inject22/`.
- k_51 «Unnamed 0»: `k4` devuelto al de `output/gd22-despues-app-sencillo/` (61 objetos, sin la
  prueba); sus datos de partida se conservan.
- INJECT7 (k_0): las mismas 37 piezas de inject22 (tabla de arriba), por encima de sus 108 objetos.

Archivo: `output/CCLocalLevels_22_inject22b.dat` (`fb1fe829…`), instalado con GD cerrado tras
comprobar que el guardado = evidencia. Solo cambian k_0 y k_51.
Observado (mensajes del usuario):

- Captura del editor «Captura de pantalla 2026-12-10 231158»: fila GIRO → 0 arriba, 90 derecha,
  180 abajo, 270 izquierda. Esfera A: 16 pinchos hacia fuera, anillo limpio alrededor del bloque.
  Esfera B: 8 pinchos hacia fuera, montados sobre el bloque (radio 30 es poco: parece una estrella).

**Verificado en GD 2.2: el pincho es el id 8 y apunta hacia arriba sin girar; la clave 6 es el
giro en grados, positivo = sentido horario (acepta decimales: 22.5, 67.5…). Un pincho en el ángulo θ
apunta hacia fuera con `6 = 90 − θ`.**

## inject23: las formas de «Crear formas» (preparado, pendiente de instalar)

El usuario pidió la página también en el modo sencillo y más formas («más bloques»). La app
(commit `f937237`) genera 7 formas solo con piezas ya verificadas: bloque 1, pincho 8 con giro en
la clave 6 y texto 914. inject23 comprueba en el juego que se ven como en la vista previa.

Script: `reports/scripts/build_inject23.py <base> <salida>`. Usa el código real de la app
(`shapes.SHAPES`). Las 12 formas van en INJECT7 (k_0) en fila, desde x 1200, con la base en y 480 y
un número encima. Por debajo, en y ≤ 315, están los triggers; inject22b ocupa x 255–1005.
Hay 237 objetos.

| Nº | Forma |
|---|---|
| 1 | esfera de 24 pinchos, radio 150, círculo de bloques dentro |
| 2, 3 | círculo de bloques de radio 3: relleno / solo el borde |
| 4 | plataforma de 6×2 con pinchos encima |
| 5 | plataforma hueca de 4×3 con pinchos debajo |
| 6 | 4 pinchos con hueco de 1, sobre bloques |
| 7 | 3 pinchos hacia abajo, bajo bloques |
| 8 | escalera que sube, de 4 escalones de 2 de ancho |
| 9 | escalera que baja, solo los escalones |
| 10 | pirámide de base 7 con pincho en la cima |
| 11 | pirámide hueca |
| 12 | texto «¡Hola!» |

Estado al prepararlo: GD abierto; el guardado = inject22b (`fb1fe829…`, escrito a las 23:09:53).
Se instala cuando el usuario cierre GD. Antes se guarda la evidencia en
`output/gd22-despues-inject22b/`, y la base de inject23 es esa evidencia.

Usuario: «vamos a dejarlo para otro momento igual si puedes publica la actualización». inject23
queda aplazado y sin instalar; el guardado no se ha tocado. Se publica la v0.6.0. Sus formas usan
solo piezas verificadas, pero ninguna forma compuesta se ha visto todavía en el juego.
