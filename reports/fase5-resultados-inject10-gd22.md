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

## Resultado de inject12

Evidencia: `output/gd22-despues-inject12/` (`CCLocalLevels.dat` = `d6b32170…`; 41/41 objetos sin
diferencias). Observado: **solo desaparece Z**. K0 (réplica exacta del bucle N de inject9), K1, K2
y K3 no se repitieron.

**Explicación más probable:** sin 87 un trigger lanzado solo actúa una vez, y en inject9 se
intercambiaron M y N al leerlos. Con ese modelo («sin 87, una sola vez»), el simulador predice
exactamente lo observado en inject10 (a = 2, b = 4, c = 1, tmp = 1: solo B y Z) y en inject11
(a2 y B en los dos programas). `bf_proposal.Assumptions.verified_gd22()` ya no afirma que se
repita sin 87; `gd22_with_multi_trigger()` añade 87 como hipótesis.

## Siguiente: inject13

L0 (réplica de N sin 87), L1 (la misma con 87), L2 (bucle de Brainfuck con 87) y el programa
c = a + b con 87 en todos sus triggers, con las comprobaciones A, B, C, T y el control Z.

## Resultado de inject13

Evidencia: `output/gd22-despues-inject13/` (`CCLocalLevels.dat` = `0d7df63d…`; 97/97 objetos sin
diferencias). Observado: **B y Z desaparecen; L1 y L2 «no están»** (se apagaron antes de llegar);
A, C, T y L0 se quedan.

1. **87 verificado jugando:** el mismo bucle se repite con 87 (L1, y la cuenta atrás L2) y sin 87
   da una sola vuelta (L0). inject9 tenía M y N intercambiados.
2. **El programa con 87 sigue fallando igual** (solo b = 4): hay un segundo problema.
   Modelos comparados (scratch `models13.py`): el que predice exactamente a = 2, b = 4, c = 1,
   tmp = 1 es **«GD solo ejecuta el primer Spawn de cada grupo»**. En el programa, el cuerpo de
   cada bucle lanza 4 grupos (tres comprobaciones de 8 bits y la vuelta); L2 solo lanzaba uno.
   Otros dos modelos encajan pero necesitan miles de eventos (bucles sin fin), menos probables.

## Siguiente: inject14

- S1: el programa con 87 y sin comprobaciones de 8 bits (un Spawn por grupo) → S1a, S1c.
- S2: el programa completo con la vuelta al bucle como primer Spawn de cada grupo → S2a, S2c.
- S3: el bucle L2 con un segundo Spawn en el cuerpo antes de la vuelta.
- Z: control.

## Resultado de inject14

Evidencia: `output/gd22-despues-inject14/` (`CCLocalLevels.dat` = `93a55213…`; 109/109 objetos,
mismo orden, única diferencia la clave 155 que GD 2.2 añade al guardar). Comparación:
`output/gd22-despues-inject14.compare.md`. Observado (mensaje del usuario, 18:23): **«S3 está ya
desaparecido, Z desaparece antes de llegar a él justo, los demás no desaparecen»**.

| Caso | Observado | Lectura |
|---|---|---|
| S1a, S1c | se quedan | el programa sin comprobaciones de 8 bits (un Spawn por cuerpo) falla igual |
| S2a, S2c | se quedan | con la vuelta como primer Spawn falla igual |
| S3 | ya no estaba al llegar | el bucle con DOS Spawn en el cuerpo se repite hasta 0 |
| Z | desaparece | control correcto |

**Descartado: «GD solo ejecuta el primer Spawn de cada grupo»** (S3 lo contradice y S1 falla sin
varios Spawn). El fallo del programa está en algo que diferencia S1 de S3 (= L2):

1. retardo de la vuelta: 0.04 s (y 0.02 s en la entrada) en el programa, 0.1 s en S3;
2. posición: triggers del programa al principio del nivel (x 105–825, y 315), los de S3 al final;
3. el cuerpo del programa tiene 3 Pickup, el de S3 uno;
4. entrada: el programa entra por un grupo de preparación (Pickup Override + Spawn 0.02 s, todo
   Spawn Triggered); S3 por triggers de contacto.

Nota: inject11 probó 0.02 s y 0.1 s, y inject12 (K3) la posición, pero sin 87, así que no
distinguen nada. Siguiente: inject15 separa las cuatro diferencias.

## inject15 (instalado 2026-12-10)

`output/CCLocalLevels_22_inject15.dat` (`977f7097…`, commit `42900e3`) copiado a `CCLocalLevels.dat`
y `CCLocalLevels2.dat` con GD cerrado; antes se comprobó que el guardado seguía igual que
`output/gd22-despues-inject14/` (copia para volver atrás). `CCGameManager*.dat` sin tocar.
Casos: V0 (control = L2), V1 (vuelta 0.04 s), V2 (0.02 s), V3 (triggers al principio), V4 (3 Pickup),
V5 (entrada por grupo de preparación), P (programa S1 con vuelta 0.1 s) → Pa, Pc; Z (control).
Observado (en curso, mensajes del usuario):

- «v6 v7 ya están desaparecidos directamente» → V6 y V7 llegan a 0 antes de que pase el jugador.

## Resultado de inject15

Evidencia: `output/gd22-despues-inject15/` (`CCLocalLevels.dat` = `aa8e068b…`; 95/95 objetos
equivalentes). Observado: **«desde V0 a V5 no aparecen directamente, Pa y Pc no desaparecen, Z
desaparece al llegar»**.

- Los seis bucles se repiten hasta 0: **ni el retardo (0.02/0.04 s), ni la posición al principio,
  ni 3 Pickup en el cuerpo, ni la entrada por grupo de preparación impiden la vuelta** (por
  separado).
- El programa falla también con la vuelta a 0.1 s: el retardo no es la causa.

## inject16 (instalado 2026-12-10)

`output/CCLocalLevels_22_inject16.dat` (`38c16877…`, commit `870987b`) copiado a los dos
`CCLocalLevels*.dat` con GD cerrado; antes, el guardado = `output/gd22-despues-inject15/`.
Contadores 1615 (Sa Sb Sc St Pa Pb Pc Pt V6 V7 K, K = control con 5), bloques V6, V7, Z.
Observado (en curso, mensajes del usuario):

- «v6 v7 ya están desaparecidos directamente» → V6 y V7 llegan a 0 antes de que pase el jugador.
- «Z desaparece cuando me acerco» → control correcto.
- Contadores (mensaje del usuario): **K = 5** (el contador 1615 con 80 = item funciona: verificado
  jugando). **Sa = 1, Sb = 4, Sc = «200 y pico y sube», St = 2; Pa = 1, Pb = 4, Pc = «100 y pico
  subiendo más lento que Sc», Pt = 2; V6 = 0, V7 = 0.**

### Lectura de inject16

- V6 (las cuatro diferencias juntas) y V7 (entrada al empezar el nivel) se repiten: el fallo
  no está en el bucle en sí.
- El estado a = 2, c = 1, tmp = 1 que se dio por bueno en inject13 era la **predicción de un
  modelo**, no una observación. El estado real con 87 es a = 1, b = 4, tmp = 2 y c subiendo
  ~1 por vuelta (S ≈ 25/s, P ≈ 10/s): **el programa no se para**.
- Se compararon 6 modelos (activación del Instant Count diferida o en el acto × Spawn
  pendiente que se reactiva: se acumula / reinicia la espera / se ignora). Solo uno da
  exactamente lo observado: **el Activate Group del Instant Count ejecuta el grupo EN EL ACTO**
  (antes del siguiente trigger del grupo) **y un Spawn pendiente que se reactiva reinicia la
  espera**. Predicción para el momento de leer los contadores: S = 1, 4, 225, 2; P = 1, 4, 110, 2;
  V6 = V7 = 0. **Hipótesis con evidencia fuerte; falta confirmarla (inject17)**.
- Mecanismo: en la última vuelta el cuerpo pone a = 0 en el acto y el «a = 0 → salir», que
  se evalúa justo después en el mismo grupo, ve el 0 y sale con el bucle aún vivo; la salida
  (restaurar a desde tmp) vuelve a poner a = 1 y los dos bucles quedan enganchados.
- Los bucles sueltos (V) no fallan porque su salida solo apaga un bloque.
- Corrección propuesta (`defer_exits`): en cada comprobación de bucle, «= 0 → salir» va
  PRIMERO y la salida pasa por un Spawn con retardo de 0.02 s. Solo con el orden no basta
  si el código de después del bucle cambia la celda (la salida se ejecutaría en el acto y el
  «> 0» la vería). inject17 lo comprueba: F y G (corrección) deben dar 3, 4, 7, 0 con
  cualquier modelo; H (solo orden) da 3, 4, 7, 0 con el modelo antiguo y a = 0, b = 4,
  c subiendo, tmp = 3 con el nuevo.

## inject17 (instalado 2026-12-10)

Evidencia de inject16: `output/gd22-despues-inject16/` (`fc006247…`, 100/100 objetos equivalentes).
`output/CCLocalLevels_22_inject17.dat` (`76c71b4d…`, commit `292b49e`) copiado a los dos
`CCLocalLevels*.dat` con GD cerrado; antes, el guardado = `output/gd22-despues-inject16/`.
Contadores Fa Fb Fc Ft Ga Gb Gc Gt Ha Hb Hc Ht K.
Observado (mensaje del usuario): **Fa 3, Fb 4, Fc 7, Ft 0; Ga 3, Gb 4, Gc 7, Gt 0; Ha 0, Hb 4,
Hc «de 200 a 300 subiendo», Ht 3; K 5.**

- **La corrección funciona** (F y G, este último con las comprobaciones de 8 bits): primer
  programa Brainfuck correcto en GD 2.2 (c = a + b, a = 3, b = 4).
- H coincide con la predicción del modelo nuevo (a = 0, b = 4, c sin parar, tmp = 3) y no con
  la del antiguo (3, 4, 7, 0): **verificado jugando que el Activate Group del Instant Count
  ejecuta el grupo en el acto**, antes del siguiente trigger del grupo (en orden de X).
- Siguiente: llevar `defer_exits` al conversor y el modelo nuevo al simulador.

## inject18: de principio a fin con la app (preparado, no instalado)

La app y `dat_cli import-bf` usan ya el conversor verificado (`38c715b`). Archivo:
`output/CCLocalLevels_22_inject18.dat` (`941123fb…`): contadores a, b, c, t (items 1–4) y K
(control, item 21 = 5) puestos con `trigger_test --suite inject18` en el nivel vacío
(`…-paso1-contadores.dat`, `47a8ef53…`), y **encima el ejemplo de la web importado con
`dat_cli import-bf`** (55 objetos: Spawn de entrada + 51 triggers + 3 salidas diferidas).
Solo cambia k_0. Simulación con el modelo verificado: a 3, b 4, c 7, t 0, termina.
Esperado jugando: a 3, b 4, c 7, t 0, K 5.
(`output/CCLocalLevels_22_inject18-paso1-app.dat` es un primer intento descartado: el orden
inverso no se puede, `trigger_test` exige un nivel vacío.)

### inject18 instalado (2026-12-10)

Copiado a los dos `CCLocalLevels*.dat` con GD cerrado; antes, el guardado =
`output/gd22-despues-inject17/` (`9eb18189…` / `76c71b4d…`). `CCGameManager*.dat` sin tocar.
Observado (mensaje del usuario): **«SII, PERFECTO, MARCAN 3 4 7 0 5»** → a 3, b 4, c 7, t 0, K 5.

**Verificado de principio a fin: un programa de gd-brainfuck-web importado con la app
(`dat_cli import-bf`, el mismo código que la GUI) funciona en GD 2.2.**

Evidencia de inject18: `output/gd22-despues-inject18/` (`2148e22b…`, 66/66 objetos equivalentes).

## inject19: tres programas de la web importados con la app (preparado, no instalado)

JSON exportados con el código de gd-brainfuck-web (`compile` + `translate`, igual que su página;
script en el scratch, la web no se modifica) en `output/inject19-json/`:

| Programa | Origen | Items | Esperado |
|---|---|---|---|
| multiplicación con bucles anidados `+++[>++++[>+<-]<-]` | Brainfuck | 1–3 | M0 0, M1 0, M2 12 |
| desbordamiento: `-` y `+`×260 | Brainfuck | 11–12 | W0 255, W1 4 |
| if/else (`x = 1` → `y = 7`, ejemplo «if» de la web) | pseudocódigo | 21–22 (+ temporales) | X 1, Y 7 |

Contadores (`trigger_test --suite inject19`, K = item 90) en el nivel vacío y encima los tres
programas con `dat_cli import-bf` (desplazados 0, 120 y 240 en Y). Archivo:
`output/CCLocalLevels_22_inject19.dat` (`b58f0a16…`, 139 objetos, solo cambia k_0).
Simulación con el modelo verificado: los valores esperados y termina. Sin la corrección, la
multiplicación (249, 4, 20) y el if/else (y = 0) fallarían.

### inject19 instalado (2026-12-10)

Copiado a los dos `CCLocalLevels*.dat` con GD cerrado; antes, el guardado =
`output/gd22-despues-inject18/` (`2148e22b…` / `941123fb…`). `CCGameManager*.dat` sin tocar.
Observado (mensaje del usuario): **«Todo OK, CORRECTO»** (los 8 contadores con los valores esperados:
M0 0, M1 0, M2 12, W0 255, W1 4, X 1, Y 7, K 5).

**Verificado jugando: bucles anidados, desbordamiento de 8 bits en los dos sentidos e if/else
compilado desde pseudocódigo, los tres exportados de la web e importados con la app, en el
mismo nivel y sin interferir.**

Evidencia de inject19: `output/gd22-despues-inject19/` (`8ba3b619…`, 139/139 objetos equivalentes).

## inject20: contadores automáticos (preparado e instalado 2026-12-10)

El conversor añade un contador (1615) con etiqueta por variable después de la fila de triggers
(`efe5baf`; el JSON de la web no conserva un «.» final, ver `bf_proposal.counter_cells`).
Sin contadores puestos a mano: dos programas exportados con la web (`output/inject20-json/`) e
importados con `dat_cli import-bf` en INJECT7 vacío (el segundo desplazado 3000 en X):

| Programa | Contadores (creados por el importador) | Esperado |
|---|---|---|
| pseudocódigo `a = 6, b = 7, p = a * b, print p` | a, b, p en x ≈ 2445–2565, y 165 | 6, 7, 42 |
| Brainfuck `++++++++[>++++++++<-]>+.` («A») | c0, c1 en x ≈ 3885–3945, y 165 | 0, 65 |

Archivo: `output/CCLocalLevels_22_inject20.dat` (`08aa938c…`, 108 objetos, solo cambia k_0);
simulación con el modelo verificado: esos valores y termina. Instalado con GD cerrado; antes,
el guardado = `output/gd22-despues-inject19/`.
Observado (mensajes del usuario):

- «me tuve que meter al editor para verlas bien porque están muy arriba» → los contadores
  automáticos (y 165, etiquetas y 225) no se ven bien jugando. En inject16–19 los contadores a
  y 105 (etiquetas y 165) sí se leían jugando.
- Fotos del EDITOR (Captura de pantalla 2026-12-10 194524 y 194639): las etiquetas se leen
  encima de cada contador (A B P, c0 c1); en el editor el contador muestra «C:<item>» (C:1 C:2
  C:3, C:31 C:32), no el valor. Con 60 de separación «C:31» y «C:32» se solapan. Los valores
  jugando no se llegaron a ver.

Evidencia de inject20: `output/gd22-despues-inject20/` (`926e7693…`, 108/108 objetos equivalentes;
solo INJECT7 distinto de lo instalado).

## inject21: contadores automáticos bajados (instalado 2026-12-10)

Mismos programas que inject20, importados con `dat_cli import-bf` tras `42e3f68` (contador y 105,
etiqueta y 165, 150 de separación, como en inject16–19). Archivo:
`output/CCLocalLevels_22_inject21.dat` (`62eaeeef…`); simulación: a 6, b 7, p 42 (x 2445–2745),
c0 0, c1 65 (x 3885–4035). Instalado con GD cerrado; antes, el guardado =
`output/gd22-despues-inject20/`.
Observado (mensajes del usuario):

- «ahora se ven perfectamente» → la disposición de los contadores automáticos se lee bien
  jugando.
- «sí, esos» → **a 6, b 7, p 42; c0 0, c1 65**.

**Verificado jugando: los contadores automáticos que crea el importador muestran el valor de
cada variable (multiplicación desde pseudocódigo con `print`, y la «A» de Brainfuck).**

Evidencia de inject21: `output/gd22-despues-inject21/` (`628998f7…`): 108/108 objetos, mismo
orden; las únicas diferencias son de GD al guardar: `155=1` en los triggers, **`155=2` en los
contadores (1615) y textos (914)** (nuevo: el valor de 155 depende del tipo de objeto) y claves
reordenadas en los 28 Instant Count. Ninguna propiedad del programa cambia.

## Prueba de la app: modo sencillo, importado por el usuario (2026-12-10 21:39)

El usuario abrió la interfaz nueva (`78a1d5b`) y, con GD cerrado, importó el ejemplo
(`gd-brainfuck-triggers.json`, c = a + b) en «Unnamed 0» (vacío) con «Importar en Geometry Dash».
Captura: «Captura de pantalla 2026-12-10 214000» (61 objetos, «Listo», botón «Deshacer»).

| Archivo | SHA-256 | Nota |
|---|---|---|
| `CCLocalLevels.dat` (21:39:44) | `26c0c28899b6b105…` | = copia validada `%LOCALAPPDATA%\GD Brainfuck Importer\guardados validados\CCLocalLevels-20261210-213939.dat` |
| `CCLocalLevels2.dat` (19:52:40) | `f6bddd5259243660…` | sin tocar (= `output/gd22-despues-inject21/`) |
| copia de seguridad `CCLocalLevels.20261210-213944-875393.dat` | `628998f7ac584cd8…` | = `output/gd22-despues-inject21/CCLocalLevels.dat` |

Es la primera vez en GD 2.2 que solo se sustituye `CCLocalLevels.dat` (en las inject se
instalaban los dos). Pregunta: ¿carga GD el nivel con el programa? Esperado: a 3, b 4, c 7, tmp 0.
Observado (mensajes del usuario):

- «si, se ven esas letras justo» (respuesta a «deberías ver a 3, b 4, c 7, tmp 0») → **correcto**.

**Verificado jugando: el modo sencillo funciona de principio a fin, y GD 2.2 carga
`CCLocalLevels.dat` aunque `CCLocalLevels2.dat` tenga datos antiguos** (como en GD 2.1, inject5/6).

Detalle de interfaz visto en la captura: tras importar, el paso 3 avisa «Este nivel ya tiene 61
objeto(s)…», que confunde justo después de un éxito.
