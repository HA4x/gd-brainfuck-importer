# Resultados de inject8 · Instant Count, Activate Group (GD 2.2)

Fecha: 2026-12-10 · Procedimiento: `procedimiento-inject8-gd22.md`.

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject8b/CCLocalLevels.dat` (copia para restaurar; el secundario = `0cc0085f…`) | `bce54a33f6909b445afc18f73c3bb904ba00a1601e629f92cbc255d0f678d627` |
| `output/CCLocalLevels_22_inject8b.dat` (instalado; 106/106) | `a0aabc746467835946b99963a4b65dca431a4f5e6d24247bd3d27d4388ceb2e9` |
| `output/gd22-despues-inject8/CCLocalLevels.dat` (escrito por GD) | `e2e03282ffb85ba11c09b2161d158c1b6652211621addc145a759436e221e819` |
| `output/gd22-despues-inject8/CCLocalLevels2.dat` | `75fe0cd242c675280b870abb0d8ea25c062e46c2aee615f68bfe565969059c45` |

Nota: inject8 se construyó primero desde `gd22-antes-inject8/` (`0cc0085f…`), pero el usuario abrió
GD antes de instalarlo y, al cerrar, GD reescribió el archivo (solo la cámara del editor de
INJECT7: `kI1`, `kI2`). La instalación se detuvo, se hizo una copia nueva y se reconstruyó
(inject8b).

Comparación (`output/gd22-despues-inject8.compare.md`): 27/27 objetos, mismo orden, editor igual;
solo la clave 155 añadida por GD (como en inject7); los otros 95 niveles idénticos.

## Jugando en modo normal (observación del usuario)

Item 11 = 2 (Pickup al principio); item 12 = 0.

| Bloque | Instant Count | Observado | Comparación cierta según «sin 88 = igual, 1 = mayor, 2 = menor» |
|---|---|---|---|
| G | 2 vs 1, sin 88 | se queda | no (2 ≠ 1) ✓ |
| H | 2 vs 1, 88=1 | desaparece | sí (2 > 1) ✓ |
| I | 2 vs 1, 88=2 | se queda | no ✓ |
| J | 0 vs 0, sin 88 (control) | desaparece | sí (0 = 0) ✓ |
| K | 0 vs 1, 88=1 | se queda | no ✓ |
| L | 0 vs 1, 88=2 | desaparece | sí (0 < 1) ✓ |

Los seis casos coinciden con la hipótesis y descartan la alternativa (1 = menor, 2 = mayor).

## Conclusiones (GD 2.2, verificado jugando)

1. **Instant Count (1811), clave 88:** sin 88 = igual, 88=1 = mayor que, 88=2 = menor que.
2. **Activate Group (56=1) del Instant Count ejecuta los triggers «Spawn Triggered» del grupo
   objetivo**, aunque estén en otra parte del nivel. Era la hipótesis que decidía la arquitectura
   del conversor (`fase5-propuesta-conversor.md`).
3. Con inject7: Spawn, Pickup (suma), Count, Toggle y Move también verificados jugando.

## Pendiente

- **Pickup Q (449 y 139):** el usuario no ha indicado todavía qué casillas muestra el editor.
- Multi Trigger (87): los bucles necesitan que un mismo trigger se ejecute varias veces.
- Override del Pickup (clave aún sin identificar).
