# Resultados de inject9 · Multi Trigger y Override (GD 2.2)

Fecha: 2026-12-10 · Procedimiento: `procedimiento-inject9-gd22.md`.

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject9/CCLocalLevels.dat` = `CCLocalLevels2.dat` (copia para restaurar) | `bce54a33f6909b445afc18f73c3bb904ba00a1601e629f92cbc255d0f678d627` |
| `output/CCLocalLevels_22_inject9.dat` (instalado; 106/106) | `5c7634e870b5db8a913c65236586e94eca3381c1b782e715baea2c4bc60a6c60` |
| `output/gd22-despues-inject9/CCLocalLevels.dat` (escrito por GD) | `bacb183176515047d1d6dc477412d1abd5ded4ff826df8dc81c938f3bc434701` |
| `output/gd22-despues-inject9/CCLocalLevels2.dat` (= inject9 tal cual) | `5c7634e8…` |

Comparación (`output/gd22-despues-inject9.compare.md`): 30/30 objetos, mismo orden, sin
diferencias (los `87` del bucle M se conservan); los otros 95 niveles idénticos.

## Jugando en modo normal (observación del usuario)

«N y P desaparecen»: M, O y R se quedan.

| Bloque | Esperado | Observado |
|---|---|---|
| M · bucle con 87 llega a 3 | desaparece | **se queda** ✗ |
| O · bucle con 87 pasa de 3 | se queda | se queda |
| N · bucle sin 87 llega a 3 | se queda | **desaparece** ✗ |
| P · Override fija item 15 = 2 | desaparece | desaparece ✓ |
| R · Override sumaría (= 7) | se queda | se queda ✓ |

## Conclusiones

1. **Override (139) verificado jugando:** el Pickup con 139=1 fija el valor del item (5 → 2).
2. **Bucle sin 87 verificado jugando (N):** Pickup «Spawn Triggered» + Spawn con 0.1 s + Instant
   Count que relanza el grupo mientras el item < 3 hace que el item llegue a 3. **En GD 2.2 los
   triggers lanzados por Spawn/Instant Count se ejecutan cada vez que se lanzan, sin 87.**
   Límite: N no tenía detector de exceso; que el bucle se pare en 3 se comprobará con el primer
   programa.
3. **Con 87 el mismo bucle NO llegó a 3 ni lo pasó (M y O se quedan).** La hipótesis «87 = Multi
   Trigger necesario para repetir» queda **refutada** para 2.2; qué hace 87 exactamente sigue sin
   identificar. Decisión: **el conversor no escribirá 87**.

## Estado del conversor Brainfuck en GD 2.2

Todas las piezas que usa la propuesta están verificadas jugando: Pickup (suma), Pickup con
Override (fija), Spawn con retardo, Instant Count con los tres modos (88), Activate Group que
ejecuta triggers «Spawn Triggered», y la repetición sin 87.

## Corrección posterior (tras inject10–12)

La conclusión 2–3 («se repite sin 87; con 87 no») **queda en duda**. Todos los bucles sin 87 de
inject10, inject11 e inject12 dieron una sola vuelta, **incluida una réplica exacta del bucle N**
(inject12 K0). En el nivel, M (x=750) estaba antes que N (x=1500): es probable que se
intercambiaran al leerlos, y entonces lo observado sería «con 87 se repite, sin 87 no», coherente
con GD 2.1 y con los bucles de los niveles del usuario (`62,1,87,1`). inject13 lo comprueba con
los dos bucles lado a lado. La conclusión 1 (Override) no se ve afectada.
