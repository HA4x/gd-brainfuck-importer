# Estado del proyecto

Última actualización: 2026-12-10 · Rama `audit-and-hardening` (commits locales, sin push).

## Verificado en el juego (GD 2.1, Linux + Bottles)

| Qué | Prueba | Evidencia |
|---|---|---|
| GD carga archivos escritos por el importador; los otros niveles quedan idénticos | inject1, inject2, inject3 | `output/CCLocalLevels_after_inject{2,3}.dat`, `backups_test/CCLocalLevels_after_inject1.dat` |
| Un bloque importado se ve y se conserva | inject2 | confirmación del usuario |
| 11 objetos importados se ven; tras «Save and Exit» GD conserva claves, valores y orden (salvo 108) | inject3 | `reports/fase1-comparacion-inject3.md` |

## Corregido en esta etapa

| Fallo | Causa | Commit |
|---|---|---|
| Enlaces 108 copiados tal cual podían unirse con objetos del destino | 108 es un identificador por nivel (GD lo renumera) | `5095e43` |
| Pulse: 51 tratado como grupo/canal al revés | hipótesis invertida (evidencia 2.1 y 2.2) | `b0cc8e5` |

## Preparado, pendiente de prueba manual (NO instalado)

| Archivo | Qué prueba | Informe |
|---|---|---|
| `output/CCLocalLevels_21_inject4.dat` | significado de 6, 4/5, 32, 21/22, 41/43, 57, 20/61, 24/25, 64/67/103, 108 | `output/CCLocalLevels_21_inject4.report.md` |
| `output/CCLocalLevels_21_inject5.dat` | Toggle, Move, Spawn + 62, Pickup + Count, con controles | `output/CCLocalLevels_21_inject5.report.md` |
| Nivel «BF KEYS REF» (lo crea el usuario en GD) | claves de Pickup, Count, Instant Count, Spawn y opciones comunes | `reference/bf_keys_ref.json` (casos A–E) |

## Hipótesis (no verificadas)

- Con evidencia estadística fuerte: 51/71 grupo objetivo; Pulse 51 = grupo solo con 52=1;
  108 = enlace por nivel; 36 = presente en todos los triggers.
- Solo formato observado: 6, 4, 5, 32, 21, 22, 41, 43, 57, 20, 61, 24, 25, 62, 87, 104, 63,
  77, 80, 88 y el resto (ver `reports/fase3-claves-gd21.md`).
- `k48` del nivel ≈ número de objetos (coincide tras «Save and Exit» en 2.1, no siempre en otros niveles).

## Pendiente

1. Probar inject4 e inject5 en el juego y comparar con `import_check compare` si se guardan.
2. Crear «BF KEYS REF» con los casos B–E y analizarlo con `ref_analysis`.
3. Con 1 y 2 verificados: corregir `converter.py` (grupo propio 57, 36, 62, Count con `spawn`,
   modos, override) con pruebas que fijen el contrato JSON de la web.
4. Programas Brainfuck mínimos (`+`, `+[-]`) según `reports/fase5-brainfuck-analisis.md`.
5. Clave 80 (items) sin remapear: decidir tras verificar su significado.

## Commits de esta etapa (locales)

`b8cec62` prueba de varios objetos · `01847a9` informe inject3 · `5095e43` enlaces 108 ·
`3143a98` inventario de claves · `e4586c8` prueba de significado (inject4) · `b0cc8e5` Pulse/52 ·
`856c19c` análisis de triggers · prueba de triggers (inject5) · BF KEYS REF ampliado ·
aviso de items y opción de enlaces · documentación y estado.
