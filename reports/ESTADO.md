# Estado del proyecto

Última actualización: 2026-12-10 (tarde) · Rama `audit-and-hardening` (commits locales, sin push).

## Estado actual: el importador de programas funciona en GD 2.2

**Verificado jugando** (GD 2.2, Steam, Windows 11): un programa hecho en gd-brainfuck-web
(Brainfuck directo o pseudocódigo), exportado a JSON e importado con la app o con
`dat_cli import-bf`, se ejecuta bien en el juego al pasar el jugador por su Spawn de entrada.

| Prueba | Qué | Resultado |
|---|---|---|
| inject17 | c = a + b con la corrección de bucles (con y sin 8 bits) | 3, 4, 7, 0 |
| inject18 | el ejemplo de la web importado con la app, de principio a fin | 3, 4, 7, 0 |
| inject19 | multiplicación con bucles anidados, desbordamiento 8 bits (−1 → 255, 260 → 4), if/else desde pseudocódigo; los tres en el mismo nivel | 0 0 12 · 255 4 · 1 7 |
| inject21 | contadores automáticos del importador: `p = a * b; print p` y la «A» en Brainfuck | 6 7 42 · 0 65 |
| app (modo sencillo) | el usuario importa el ejemplo con «Importar en Geometry Dash»; solo se sustituye `CCLocalLevels.dat` (`CCLocalLevels2.dat` antiguo) | 3 4 7 0 |

Hechos de GD 2.2 en los que se basa el conversor (`Assumptions.verified_gd22_loops()`), todos
verificados jugando: Pickup (+/−, Override 139), Spawn con retardo (63), Instant Count con modos
(88: sin = igual, 1 = mayor, 2 = menor) y Activate Group (56), Multi Trigger (87) para repetir,
contador 1615 con 80 = item, y **el Instant Count ejecuta su grupo en el acto** (inject16/17): por
eso cada salida de bucle se evalúa primero y se lanza con 0.02 s de retardo (`defer_loop_exits`).
Detalle y evidencias: `reports/fase5-resultados-inject10-gd22.md`.

**Guardado activo de GD:** inject21 tal como lo dejó GD (`output/gd22-despues-inject21/`,
`628998f7…`). Solo el nivel «INJECT7» (k_0) tiene objetos de prueba; los otros 95 niveles son
los del usuario sin cambios. Copia limpia para restaurar: `output/gd22-antes-inject10/`
(`bce54a33…`; INJECT7 vacío). Copia original de Windows: `output/gd22-windows-original/`.

### Límites conocidos

- Los items (`80`) del programa no se renumeran: la app avisa si coinciden con los del nivel de
  destino. Usar un nivel vacío o sin contadores.
- Contadores automáticos (inject21, verificado jugando): tras la fila de triggers, un contador
  con etiqueta por variable (en Brainfuck directo, c0, c1…; hasta 16; sin las temporales tmp*/ctl*
  de la web). Muestran números: el texto de `out "Hola"` no se ve, porque el JSON de la web no
  conserva un `.` final. Se desactivan con la casilla de la app o `--no-counters`.
- `,` (entrada) no tiene equivalente en GD (la web deja un Pickup de marcador).
- Cada paso tarda 0.02 s y cada vuelta de bucle algo más: los programas largos tardan.
- Conversor clásico (`python -m gd_brainfuck_importer`): antiguo, no funciona en el juego.

---

## Histórico (antes de inject10)

Última actualización: 2026-12-10 (paso a Windows 11 y GD 2.2) · Rama `audit-and-hardening` (commits locales, sin push).

> **Objetivo desde el 2026-12-10: GD 2.2 (Steam, Windows 11).** Lo verificado en GD 2.1 sirve de
> referencia y hay que repetirlo en 2.2. Siguiente prueba: `reports/procedimiento-inject7-gd22.md`.
> Copia de solo lectura del guardado de 2.2: `output/gd22-windows-original/`.
>
> **inject7 (GD 2.2, `reports/fase4-resultados-inject7-gd22.md`):** verificado jugando Toggle
> (apaga), Move (Y positivo = arriba), Spawn → Toggle «Spawn Triggered» de otro grupo, Pickup +
> Count encadenados; controles correctos (6/6 casos). GD 2.2 añade la
> clave 155 a todos los objetos (significado sin identificar).
>
> **inject8 (GD 2.2, `reports/fase4-resultados-inject8-gd22.md`):** verificado jugando que el
> Instant Count compara con 88 (sin 88 = igual, 1 = mayor, 2 = menor) y que su Activate Group (56=1)
> ejecuta los triggers Spawn Triggered del grupo objetivo (6/6 casos). En el editor: 139 = Override
> del Pickup; 449 sin casilla visible. Pendiente: Multi Trigger (87) y Override al jugar.
>
> **inject9 (GD 2.2, `reports/fase4-resultados-inject9-gd22.md`):** Override (139) fija el valor
> (verificado jugando). Un bucle Spawn + Instant Count se repite SIN 87; con 87 no se repite: el
> conversor no escribe 87. **Todas las piezas de la propuesta del conversor están verificadas
> jugando en 2.2**: `Assumptions.verified_gd22()` en `bf_proposal.py` (sin bloqueos para el
> ejemplo de la web; en simulación, mismo resultado que la web). Siguiente: un programa Brainfuck
> real en el juego.
>
> **inject10 (`reports/fase5-resultados-inject10-gd22.md`):** primer programa Brainfuck (c = a + b)
> en el juego: **falla** (solo b = 4 correcto; control positivo). El archivo es correcto; el fallo
> está en la ejecución. Diagnóstico preparado: `output/CCLocalLevels_22_inject11.dat` (`a877fb4f…`).
>
> **Guardado activo:** inject10 tal como lo dejó GD (`ee2ef2ce…`, guardado en
> `output/gd22-despues-inject10/`; secundario `471b577c…`). Copia para restaurar:
> `output/gd22-antes-inject10/` (`bce54a33…`). `CCGameManager*.dat` nunca se tocan.

## Verificado en el juego (GD 2.1, Linux + Bottles)

| Qué | Prueba | Evidencia |
|---|---|---|
| GD carga archivos escritos por el importador; los otros niveles quedan idénticos | inject1, inject2, inject3 | `output/CCLocalLevels_after_inject{2,3}.dat`, `backups_test/CCLocalLevels_after_inject1.dat` |
| Un bloque importado se ve y se conserva | inject2 | confirmación del usuario |
| 11 objetos importados se ven; tras «Save and Exit» GD conserva claves, valores y orden (salvo 108) | inject3 | `reports/fase1-comparacion-inject3.md` |
| GD conserva los valores de 6, 4, 5, 32, 21, 41, 43, 57, 20, 61, 24, 25, 64, 67, 103, 108 en 57/58 objetos; descarta `22` en el bloque ID 1 | inject4 | `reports/fase3-resultados-inject4.md` |
| Tras guardar, GD reordena los objetos (por secciones de 100 de X) sin perder ninguno | inject4, inject5 | ídem |
| GD conserva los 7 triggers de inject5 (Toggle, Move, Spawn, Pickup, 2 Count) con todas sus claves | inject5 | `reports/fase4-resultados-inject5.md` |
| Correspondencia clave → campo del editor: 51, 80, 77, 62, 57 (en trigger), 28/29 (×3), 10, 30, sin 56, sin 63 | inject5 (Edit Object) | ídem |
| GD escribe `CCLocalLevels2.dat` además de `CCLocalLevels.dat` al guardar | inject4, inject5, inject6 | `reports/archivos-secundarios-gd.md` |
| 57 de un bloque se muestra como su grupo en Edit Group (bloque A → 1; su etiqueta, sin grupo) | inject6 | `reports/fase4-resultados-inject6.md` |
| GD arranca con `CCLocalLevels.dat` aunque `CCLocalLevels2.dat` tenga otros datos | inject5, inject6 | ídem |

## Conversor Brainfuck (sin modificar)

No genera un programa funcional en GD 2.1: Count con el valor de comparación en 51, sin grupo propio
(57), sin 62/36, sin modos ni override, sin Spawn de entrada. Propuesta no conectada en
`gd_brainfuck_importer/bf_proposal.py`: bloquea mientras falten 87, los modos del Instant Count y la
verificación de Activate Group; en simulación reproduce el resultado de la web.

## Corregido en esta etapa

| Fallo | Causa | Commit |
|---|---|---|
| Enlaces 108 copiados tal cual podían unirse con objetos del destino | 108 es un identificador por nivel (GD lo renumera) | `5095e43` |
| Pulse: 51 tratado como grupo/canal al revés | hipótesis invertida (evidencia 2.1 y 2.2) | `b0cc8e5` |

## Preparado, pendiente de prueba manual (NO instalado)

| Archivo | Qué prueba | Informe |
|---|---|---|
| `output/CCLocalLevels_21_inject4.dat` | significado de las claves: **probado en GD, pero faltan las observaciones** (columna «Observado» vacía) | `output/CCLocalLevels_21_inject4.report.md` |
| `output/CCLocalLevels_21_inject5.dat` | **hecho**: editor y guardado verificados; comportamiento al jugar no concluyente (efectos fuera de pantalla) | `reports/fase4-resultados-inject5.md` |
| `output/CCLocalLevels_21_inject6.dat` | **instalado**; 57 aclarado; falta jugar en modo normal y anotar A–F | `reports/fase4-resultados-inject6.md` |
| Nivel «BF KEYS REF» (lo crea el usuario en GD) | claves de Pickup, Count, Instant Count, Spawn y opciones comunes | `reference/bf_keys_ref.json` (casos A–E) |

## Estado del guardado activo de GD

**Restaurado** (2026-12-10 13:52): `CCLocalLevels.dat` y `CCLocalLevels2.dat` = BK5 = original
(`fee1fa9d…`), los dos coherentes. Lo que escribió GD durante inject6 está en `output/`.
Manifiesto `output/manifiesto_antes_restaurar.sha256`: 14/14 antes y después.
`CCGameManager*.dat` no se tocaron (no contienen niveles).

## Hipótesis (no verificadas)

- Comportamiento al jugar de Toggle, Move, Spawn, Pickup y Count: **sin verificar**.
- Con evidencia estadística fuerte: 71 segundo grupo; Pulse 51 = grupo solo con 52=1;
  108 = enlace por nivel; 36 = presente en todos los triggers.
- Solo formato observado: 6, 4, 5, 32, 21, 22, 41, 43, 57, 20, 61, 24, 25, 62, 87, 104, 63,
  77, 80, 88 y el resto (ver `reports/fase3-claves-gd21.md`).
- `k48` del nivel ≈ número de objetos (coincide tras «Save and Exit» en 2.1: 1, 11, 58; no siempre en otros niveles).
- Orden por secciones de 100 de X al guardar: 0 excepciones en Future Funk 2; 65/84 niveles de 2.2.
- `22` solo se guarda en tipos de objeto que la admiten: 0 de 100 532 objetos ID 1 reales la llevan.
- Por qué GD añadió la entrada 1004 al `kS38` en inject4 y no en inject3: desconocido.

## Pendiente

1. Comportamiento de los triggers al jugar: reinstalar inject6 (pasos 0–1 de
   `reports/procedimiento-inject6.md`, partiendo ahora del original `fee1fa9d…`), jugar en modo
   normal, anotar A–F y restaurar los dos archivos.
1b. Anotar (si se recuerdan o repitiendo inject4) las observaciones de inject4.
2. Crear «BF KEYS REF» con los casos B–E y analizarlo con `ref_analysis`.
2b. Verificar que un Instant Count con Activate Group EJECUTA los triggers «Spawn Triggered» del grupo
   (decide la arquitectura del conversor).
3. Con 1, 2 y 2b verificados: sustituir `converter.py` por la propuesta `bf_proposal.py` (con autorización),
   quitar los 4 `expectedFailure` de `tests/test_bf_proposal.py` y probar programas mínimos en GD.
   Análisis completo: `reports/fase5-propuesta-conversor.md`.
4. Programas Brainfuck mínimos (`+`, `+[-]`) según `reports/fase5-brainfuck-analisis.md`.
5. Clave 80 (items) sin remapear: decidir tras verificar su significado.

## Commits de esta etapa (locales)

`b8cec62` prueba de varios objetos · `01847a9` informe inject3 · `5095e43` enlaces 108 ·
`3143a98` inventario de claves · `e4586c8` prueba de significado (inject4) · `b0cc8e5` Pulse/52 ·
`856c19c` análisis de triggers · prueba de triggers (inject5) · BF KEYS REF ampliado ·
aviso de items y opción de enlaces · documentación y estado · `b957e17` comparador (orden, normalizaciones, editor) · resultados de inject4 y auditoría de inject5 · `9511419` claves vistas en el editor · `ac198f5` batería inject6 · resultados de inject5 · `e6d949f` archivos secundarios · resultados de inject6.
