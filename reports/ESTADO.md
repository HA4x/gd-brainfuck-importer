# Estado del proyecto

Última actualización: 2026-12-10 (tras inject5) · Rama `audit-and-hardening` (commits locales, sin push).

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
| GD escribe `CCLocalLevels2.dat` además de `CCLocalLevels.dat` al guardar | inject4, inject5 | ídem |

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
| `output/CCLocalLevels_21_inject6.dat` | mismos triggers con los efectos en pantalla + aclarar 57 en bloques | `reports/procedimiento-inject6.md` |
| Nivel «BF KEYS REF» (lo crea el usuario en GD) | claves de Pickup, Count, Instant Count, Spawn y opciones comunes | `reference/bf_keys_ref.json` (casos A–E) |

## Estado del guardado activo de GD

`CCLocalLevels.dat` = versión guardada por GD tras inject5 (`b2c7da2b…`), **no el original**.
Original en BK5 (`CCLocalLevels_BACKUP_antes_inject5.dat` y `output/CCLocalLevels_BK5_antes_inject5.dat`,
`fee1fa9d…`). La restauración queda a decisión del usuario.

## Hipótesis (no verificadas)

- Comportamiento al jugar de Toggle, Move, Spawn, Pickup y Count: **sin verificar**.
- 57 en bloques: GD la conserva, pero la lectura en Edit Group fue «sin grupo» (contradicción pendiente).
- Con evidencia estadística fuerte: 71 segundo grupo; Pulse 51 = grupo solo con 52=1;
  108 = enlace por nivel; 36 = presente en todos los triggers.
- Solo formato observado: 6, 4, 5, 32, 21, 22, 41, 43, 57, 20, 61, 24, 25, 62, 87, 104, 63,
  77, 80, 88 y el resto (ver `reports/fase3-claves-gd21.md`).
- `k48` del nivel ≈ número de objetos (coincide tras «Save and Exit» en 2.1: 1, 11, 58; no siempre en otros niveles).
- Orden por secciones de 100 de X al guardar: 0 excepciones en Future Funk 2; 65/84 niveles de 2.2.
- `22` solo se guarda en tipos de objeto que la admiten: 0 de 100 532 objetos ID 1 reales la llevan.
- Por qué GD añadió la entrada 1004 al `kS38` en inject4 y no en inject3: desconocido.

## Pendiente

1. Aclarar 57 en bloques (Edit Group del bloque, no de la etiqueta) y probar el comportamiento con inject6
   (`reports/procedimiento-inject6.md`).
1b. Anotar (si se recuerdan o repitiendo inject4) las observaciones de inject4.
2. Crear «BF KEYS REF» con los casos B–E y analizarlo con `ref_analysis`.
3. Con 1 y 2 verificados: corregir `converter.py` (grupo propio 57, 36, 62, Count con `spawn`,
   modos, override) con pruebas que fijen el contrato JSON de la web.
4. Programas Brainfuck mínimos (`+`, `+[-]`) según `reports/fase5-brainfuck-analisis.md`.
5. Clave 80 (items) sin remapear: decidir tras verificar su significado.

## Commits de esta etapa (locales)

`b8cec62` prueba de varios objetos · `01847a9` informe inject3 · `5095e43` enlaces 108 ·
`3143a98` inventario de claves · `e4586c8` prueba de significado (inject4) · `b0cc8e5` Pulse/52 ·
`856c19c` análisis de triggers · prueba de triggers (inject5) · BF KEYS REF ampliado ·
aviso de items y opción de enlaces · documentación y estado · `b957e17` comparador (orden, normalizaciones, editor) · resultados de inject4 y auditoría de inject5 · `9511419` claves vistas en el editor · `ac198f5` batería inject6 · resultados de inject5.
