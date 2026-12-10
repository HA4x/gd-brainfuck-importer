# Resultados de inject10 · primer programa Brainfuck en GD 2.2

Fecha: 2026-12-10 · Procedimiento: `procedimiento-inject10-gd22.md`.

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject10/CCLocalLevels.dat` = `CCLocalLevels2.dat` (copia para restaurar) | `bce54a33f6909b445afc18f73c3bb904ba00a1601e629f92cbc255d0f678d627` |
| `output/CCLocalLevels_22_inject10.dat` (instalado; 106/106; 76 objetos) | `471b577c114a24ecc4ef8341876084897c0a514cc8beee65c1e55d37f86ba78d` |
| `output/gd22-despues-inject10/CCLocalLevels.dat` (escrito por GD) | `ee2ef2cefe7f8fedab813031beacd47f95a44c496f269b03c30d694cd471318f` |
| `output/gd22-despues-inject10/CCLocalLevels2.dat` (= inject10 tal cual) | `471b577c…` |

Comparación: 76/76 objetos sin diferencias; los otros 95 niveles idénticos. **El archivo es
correcto: el fallo está en la ejecución.**

## Observado (usuario, modo normal)

«Solo B y Z se van».

| Bloque | Comprueba | Esperado | Observado |
|---|---|---|---|
| A | a = 3 | desaparece | se queda ✗ |
| B | b = 4 | desaparece | desaparece ✓ |
| C | c = 7 | desaparece | se queda ✗ |
| T | tmp = 0 | desaparece | se queda ✗ |
| X | control c > 7 | se queda | se queda ✓ |
| Z | control item sin usar = 0 | desaparece | desaparece ✓ |

Z confirma que las comprobaciones funcionan.

## Análisis

El programa (c = a + b) tiene cuatro bucles seguidos: a → c y tmp; tmp → a; b → c y tmp;
tmp → b. Cada bucle: `G2: si a > 0 → cuerpo G3; si a == 0 → siguiente bucle`, y el cuerpo
termina con `Spawn → G2 (0.04 s)`; los pasos usan Spawn de 0.02 s.

- El resultado es compatible con que **el primer bucle se detuvo antes de terminar o no llegó a
  salir**: a < 3, c y tmp parciales (c ≤ 3 < 7), y el bucle de b no llegó a ejecutarse (b sigue
  en 4).
- Modelos simulados (`scratchpad/models10.py`): «cola» (el del simulador de la web) predice el
  resultado correcto; «activación inmediata» del Instant Count se desboca. **Ninguno coincide**
  con lo observado: hay un comportamiento de GD que todavía no conocemos.
- Diferencia con el bucle que sí funcionó (inject9 N): allí el retardo era 0.1 s; aquí 0.02 s
  (≈ 1 fotograma a 60 fps) y 0.04 s.

## Siguiente: inject11 (diagnóstico)

Dos copias del mismo programa en paralelo (items y grupos separados):
1. Tick 0.02 s (igual que inject10) con comprobaciones de cuántas vueltas dio el primer bucle.
2. Tick 0.1 s (retardos × 5) con las comprobaciones finales.

## Resultado de inject11 (diagnóstico)

Evidencia: `output/gd22-despues-inject11/` (`CCLocalLevels.dat` = `e5e7b727…`; 144/144 objetos sin
diferencias; 95 niveles idénticos). Observado: desaparecen **a2**, **B** y **Z** (el usuario
escribió «2»; se interpreta como a2).

- Programa rápido (0.02 s): a = 2, c ≠ 3, tmp ≠ 3 → **el primer bucle dio exactamente una vuelta
  y no volvió a empezar**.
- Programa lento (0.1 s): solo b = 4 → **el mismo fallo: no es la velocidad**.

Diferencias con el bucle que sí se repitió (inject9 N): cuenta hacia abajo con «> 0» y «= 0» sin
77; el cuerpo lanza además grupos de comprobación de 8 bits; los triggers están delante del jugador
en pantalla. inject12 las aísla de una en una (K0 réplica de N, K1, K2, K3) con el control Z.
