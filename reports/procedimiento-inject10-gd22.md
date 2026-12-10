# Procedimiento inject10 · primer programa Brainfuck en GD 2.2

Fecha: 2026-12-10 · Batería `inject10` de `trigger_test` · Nivel INJECT7 (vacío).

## Qué se prueba

El programa de ejemplo de gd-brainfuck-web (`examples/gd-brainfuck-triggers.json`: c = a + b con
a = 3, b = 4, bucles y una celda temporal) traducido por `bf_proposal.propose` con
`Assumptions.verified_gd22()`. Solo usa claves verificadas jugando en GD 2.2 (inject7–9): Pickup
(suma y Override 139), Spawn con retardo 0.02 s, Instant Count (88) con Activate Group (56), 57,
62 y 36; sin 87. En simulación deja a = 3, b = 4, c = 7, tmp = 0 tras 68 eventos.

52 objetos de programa (Spawn de entrada en x=45 que se activa al empezar; 51 triggers «Spawn
Triggered» en una fila en y=315) y 24 de comprobación.

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject10/CCLocalLevels.dat` = `CCLocalLevels2.dat` (copia para restaurar) | `bce54a33f6909b445afc18f73c3bb904ba00a1601e629f92cbc255d0f678d627` |
| `output/CCLocalLevels_22_inject10.dat` (106/106; 76 objetos) | `471b577c114a24ecc4ef8341876084897c0a514cc8beee65c1e55d37f86ba78d` |

## Comprobaciones (al pasar el jugador, mucho después de que acabe el programa)

| Bloque | Comprueba | Si el programa funciona |
|---|---|---|
| A | a (item 1) = 3 | desaparece |
| B | b (item 2) = 4 | desaparece |
| C | c (item 3) = 7 | desaparece |
| T | tmp (item 4) = 0 | desaparece |
| X | control: c > 7 | se queda |
| Z | control: item 20 (sin usar) = 0 | desaparece |

Si Z no desaparece, las comprobaciones no funcionan y el resto no se puede interpretar.

## Pasos

Como inject9: no abrir GD hasta confirmar la instalación; instalar sobre `CCLocalLevels.dat` con
autorización (comprobando `bce54a33…`); jugar en modo normal y anotar A, B, C, T, X, Z; cerrar
GD; evidencia sin sobrescribir; restaurar los dos archivos desde `output/gd22-antes-inject10/`.
