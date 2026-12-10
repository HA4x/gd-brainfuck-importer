# Fase 4 · Resultados de inject5 (triggers)

Fecha: 2026-12-10 · Rama `audit-and-hardening`

## Archivos

| Archivo | SHA-256 | Origen |
|---|---|---|
| `output/CCLocalLevels_21_inject5.dat` | `a9ce47f24c211cbd8f203a056f8d7f38a2ee959438acf954fb808d0ea67ebff4` | importador |
| `output/CCLocalLevels_BK5_antes_inject5.dat` (solo lectura) | `fee1fa9d445f5582d7180544f3af2ae32650e1497c5a78ff5ee06e767e357bcc` | copia del original antes de instalar |
| `…/GeometryDash/CCLocalLevels_BACKUP_antes_inject5.dat` | `fee1fa9d…7bcc` | BK5 junto al guardado |
| `output/CCLocalLevels_after_inject5.dat` (solo lectura) | `b2c7da2b31bd77e97301ede062e0d95da148b235359b9f7e0d5691ce374ef1db` | GD 2.1, `CCLocalLevels.dat` (13:33:01) |
| `output/CCLocalLevels2_after_inject5.dat` (solo lectura) | `a84b06266a9ba01e6fbfc85f660dc26d2262d159ae584c2e62af768006497a40` | GD 2.1, `CCLocalLevels2.dat` (13:30:57) |
| `output/CCLocalLevels_after_inject5.compare.md`, `output/CCLocalLevels2_after_inject5.compare.md` | — | comparaciones |

**Estado del guardado activo:** `CCLocalLevels.dat` contiene ahora la versión guardada por GD tras
inject5 (`b2c7da2b…`), **no el original**. No se ha restaurado BK5 (el usuario lo pidió así).
`CCLocalLevels2.dat` también es de inject5.

## 1. Lo que GD 2.1 guardó (comparación de archivos)

- **19/19 objetos con texto idéntico** en los dos archivos de GD; ninguno añadido ni eliminado.
  Todos los triggers conservan todas sus claves, incluida `36,1`, `62,1` y `57,3` en T7, y `57` en
  los bloques A–E.
- Orden: 18 objetos cambian de sitio y el nuevo orden es el de **secciones de 100 de X** (igual
  que en inject4). Los dos Count (x = 280, sección 2) quedan antes que el resto (sección 3).
- Datos del editor: **idénticos** (en inject4 GD añadió una entrada 1004 al kS38; aquí no).
- Otros niveles: idénticos byte a byte.
- Metadatos nuevos o cambiados: `k18` 1 → 2 (`…2.dat`) → 4 (principal), `k23` → 1, `k48` → 19
  (= número de objetos), `k80` → 67, `kI1/kI2/kI3` (cámara del editor, hipótesis).
  `k18` aumenta entre las dos escrituras, cuando el usuario jugó el nivel: es coherente con un
  contador de intentos, sin verificar.
- GD escribe **dos archivos** al guardar: `CCLocalLevels2.dat` y, después, `CCLocalLevels.dat`
  (también ocurrió en inject4: `CCLocalLevels2.dat` era idéntico a la evidencia).

## 2. Lo que muestra el editor (observación del usuario, capturas)

| Trigger | Claves escritas | Edit Object en GD 2.1 |
|---|---|---|
| T1 Toggle | `36,1,51,1` | Group ID 1 · Activate Group ☐ · Touch ☐ · Spawn ☐ |
| T2 Move | `36,1,51,2,28,0,29,60,10,0.5,30,0,85,2` | Move X 0 · **Move Y 20** · Move Time 0.50 · Easing None · Target Group ID 2 · Use Target ☐ · Lock X/Y ☐ · Touch ☐ · Spawn ☐ |
| T3 Spawn | `36,1,51,3` | Group ID 3 · Delay 0 · Touch ☐ · Spawn ☐ · Editor Disable ☐ |
| T4 Pickup | `36,1,80,7,77,3` | Item ID 7 · Count 3 · Touch ☐ · Spawn ☐ |
| T5 Count | `36,1,51,5,80,7,77,3` | Item ID 7 · Target ID 5 · Target Count 3 · Activate Group ☐ · Multi Activate ☐ · Touch ☐ · Spawn ☐ |
| T6 Count | `36,1,51,6,80,8,77,3` | Item ID 8 · Target ID 6 · Target Count 3 · (resto ☐) |
| T7 Toggle | `57,3,62,1,36,1,51,4` | Group ID 4 · Activate Group ☐ · Touch ☐ · **Spawn Triggered ☑** · Multi Trigger ☐ · Edit Group: **Group ID 3** |

Edit Group de los bloques A–F: el usuario leyó «sin grupo».

## 3. Contraste con triggers reales (Future Funk 2, brainfcktest)

- Move: **4 142/4 142** valores de `28`/`29` en 2.1 son múltiplos de 3 → coherente con
  «guardado = valor del editor × 3» (60 ↔ 20). En 2.2, 990 de 24 912 no lo son.
- Move: 2 069/2 071 valores de `10` tienen como mucho 2 decimales (el editor muestra 0.50).
- `62` aparece siempre junto a `57` (376/376 triggers de Future Funk 2).
- Valores por defecto omitidos: hay Count e Instant Count sin `77` (Target Count 0) y Count con
  `56,1` + `104,1`; Pickup con `77` negativo (`-3`, `-2`).
- La forma de los triggers de inject5 coincide con la de brainfcktest (creado en GD por el usuario).

## 4. Hipótesis: estado tras inject5

| Hipótesis | Estado | Evidencia |
|---|---|---|
| GD carga, conserva y vuelve a guardar los triggers escritos por el importador | **verificado** | 19/19 idénticos tras Save and Exit |
| 51 → Group ID / Target Group ID / Target ID | **verificado en el editor** | T1–T6 |
| 80 → Item ID (Pickup, Count) | **verificado en el editor** | T4–T6 |
| 77 → Count (Pickup) / Target Count (Count) | **verificado en el editor** | T4–T6 |
| 62 → Spawn Triggered | **verificado en el editor** | T7 (☑ con 62=1; ☐ sin 62) |
| 57 en un trigger → su grupo | **verificado en el editor** | T7: Edit Group 3 |
| 28/29 → Move X/Y, guardado × 3 | **verificado en el editor** (un valor) + estadística | T2: 60 → 20 |
| 10 → Move Time; 30=0 → Easing None | **verificado en el editor** | T2 |
| Sin 56 → Activate Group desmarcado | **verificado en el editor** | T1, T5–T7 |
| Spawn sin 63 → Delay 0 | **verificado en el editor** | T3 |
| 57 en un bloque → su grupo | **contradicción pendiente** | GD conservó `57` en A–E al reescribirlos, pero la lectura fue «sin grupo» |
| Comportamiento al jugar (Toggle, Move, Spawn, Pickup + Count) | **sin verificar** | la observación no fue concluyente (ver §5) |
| Move: 20 en el editor = cuántos bloques | sin verificar | — |
| `36` | solo se sabe que GD la conserva; no aparece en el editor | — |

## 5. Por qué la prueba al jugar no fue concluyente (fallo de diseño de inject5)

- Todos los triggers estaban en x = 280–300 y los bloques entre x = 600 y 1 620, y C se
  desactivaba desde x = 3 000. Cuando se activaban los triggers, D, E, C y F estaban fuera de
  pantalla; solo podía verse el estado al llegar, no el cambio.
- Las etiquetas estaban 45 unidades por encima de cada bloque. Esto puede explicar la lectura
  «sin grupo» si al seleccionar se escogió la etiqueta (texto, sin grupo) en vez del bloque. **Es
  una posibilidad, no está comprobado.**

**Corrección:** `output/CCLocalLevels_21_inject6.dat` (batería `inject6` de `trigger_test`):
mismas claves de trigger que inject5 (comprobado por un test), pero cada trigger está
150–200 unidades antes de su bloque, los casos están separados 450 unidades, los bloques a
y = 105 y las etiquetas 60 unidades más arriba. No está instalado.

## 6. Pruebas adicionales necesarias en el juego

1. **Aclarar 57 en bloques** (rápido, en el nivel actual o en inject6): seleccionar solo el
   bloque A (no la letra) → Edit Group → anotar los grupos.
2. **Comportamiento:** jugar inject6 y anotar A–F (ver `procedimiento-inject6.md`).
3. Más adelante: Toggle con `56,1`, Spawn con `63`, Count con `104`, Instant Count (`88`) →
   «BF KEYS REF» casos B–E.
