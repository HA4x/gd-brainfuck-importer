# Fase 5 · Conectar programas Brainfuck con objetos y triggers: análisis

> Actualizado por `fase5-propuesta-conversor.md` (tras inject4–6): estado de la evidencia,
> errores confirmados y propuesta de corrección.

Fecha: 2026-12-10 · Rama: `audit-and-hardening` · **El conversor no se ha modificado.**

Archivos analizados (solo lectura): `gd_brainfuck_importer/converter.py`,
`gd_objects.py`, `level_builder.py`, `json_loader.py` y, en el proyecto
hermano, `gd-brainfuck-web/src/gd.js` (genera el JSON que se importa).

## 1. Cómo traduce la web un programa Brainfuck (gd.js)

- Cada celda *i* de la cinta → Item ID `itemBase + i`.
- Cada paso del programa → un grupo; el trigger Spawn del final de cada grupo
  lanza el grupo siguiente (con un retardo `tick`, 0.02 s por defecto).
- `+`/`-` → Pickup (suma/resta); `[-]` → Pickup con *override* (= 0).
- `[` `]` → grupo con Count: «Item > 0» lanza el cuerpo, «Item = 0» la salida.
- Envoltura de 8 bits: Count (> 255 / < 0) + Pickup ∓256.
- `.` → Item Display; `,` → Pickup *override* (marcador).
- Cada trigger del JSON: `{id, type, group, item, count, override, target,
  mode, spawn, multi, delay, note}`. **`group` es el grupo AL QUE PERTENECE el
  trigger.** En Count, `target` es el valor con el que se compara y `spawn`
  el grupo que se lanza.

## 2. Qué hace hoy `converter.py` con ese JSON

| Campo del JSON | Pickup | Spawn | Count | Problema |
|---|---|---|---|---|
| `group` (grupo propio) | ignorado | ignorado | ignorado | **Sin 57 los triggers no pertenecen a ningún grupo: la cadena de Spawn no puede funcionar** |
| `item` | 80 | — | 80 | coherente con la hipótesis |
| `count` | 77 | — | 77 (si existe) | en Count la web no envía `count` |
| `target` | — | 51 | **51** | **En Count, `target` es el valor de comparación (0 o 255), no un grupo** |
| `spawn` | — | — | ignorado | **el grupo que debería lanzar el Count se pierde** |
| `mode` (equals/larger/smaller) | — | — | ignorado | el Count (1611) de GD solo dispara al llegar a un valor; las comparaciones parecen ser del Instant Count (1811) — sin verificar |
| `override` | ignorado | — | — | `[-]` y `,` dejan de ser «= valor» |
| `multi` | — | — | 104 | hipótesis |
| `delay` | — | 63 | — | coherente con lo que escribe GD (brainfcktest: `63,3.25781`) |
| — | sin 36 | sin 36 | sin 36 | **todos los triggers que escribe GD 2.1 llevan `36,1`** (7 645/7 645 triggers conocidos en Future Funk 2 y los 3 de brainfcktest; otros 58 objetos fuera de la lista de triggers también lo llevan: 1816, 1614, 1275, 22, 27, 32, 33…) |
| — | sin 62 | sin 62 | sin 62 | sin «spawn triggered» se activarían al pasar el jugador por su X, no cuando los lance un Spawn |

Además, `trigger_coordinates` coloca los triggers en una rejilla desde
x = 0 con 30 de separación: si se activan por posición, se disparan todos al
empezar el nivel, en orden de columnas, no en el orden del programa.

**Conclusión:** el conversor actual no puede ejecutar un programa Brainfuck en
GD; sirve como esqueleto de serialización. No se corrige todavía (regla del
proyecto: no tocar el conversor hasta documentar los triggers). Lo que falta
se puede medir con las pruebas de abajo.

## 3. Lo que ya sabemos (por evidencia)

| Elemento | Evidencia | Estado |
|---|---|---|
| Formato del archivo, niveles y objetos | inject1–3 cargados en GD 2.1 | **verificado en el juego** |
| Importar objetos sin alterar sus valores | inject3 + «Save and Exit» | **verificado en el juego** |
| Forma de Pickup/Count/Spawn que escribe GD 2.1 | brainfcktest: `1817: 36,1,80,2,77,5` · `1611: 36,1,51,3,80,5,77,5` · `1268: 36,1,51,1,63,3.25781` | observado (formato) |
| 51 = grupo objetivo | estadística 2.2 (88.7 % frente a 22.5 % por azar) | evidencia fuerte, sin verificar |
| 62 = spawn triggered, 87 = multi trigger | aparecen juntos en triggers con grupo (Move, Spawn, Pickup…) | sin verificar |
| 104 = multi activate (Count) | 7 Count en Future Funk 2 | sin verificar |

## 4. Escalera de pruebas pequeñas (cada una se apoya en la anterior)

1. **inject4** (preparado): significado de claves de objetos (6, 4/5, 32, 21/22,
   HSV, 57, capas, 108…).
2. **inject5** (preparado): Toggle, Move, Spawn → grupo con 62, Pickup + Count,
   con controles.
3. **BF KEYS REF ampliado** (manual, sin archivos generados): el usuario crea en
   GD 2.1 un nivel «BF KEYS REF» con los casos de `reference/bf_keys_ref.json`.
   Ya existían A1–A4 (Pickup); se añaden B (Count: Activate Group, Multi
   Activate), C (Instant Count: Equals/Larger/Smaller), D (Spawn: delay) y E
   (Spawn Triggered, Multi Trigger, grupo en un trigger). `ref_analysis` compara
   después qué claves cambian en cada caso.
4. **Programa de 1 instrucción** `+` con salida visible: Pickup item 1 += 1 →
   Count item 1 = 1 → Toggle de un bloque. Generado solo con claves ya
   verificadas en 2 y 3.
5. **`+[-]`**: bucle mínimo (Count o Instant Count + Spawn con delay).
6. **Programas pequeños** de la web (p. ej. `++>+++[<+>-]`) comparando el
   resultado con el simulador de `gd.js`.

Solo cuando 2 y 3 estén verificados se corregirá `converter.py` (con pruebas
que fijen el contrato JSON de la web).

## 5. Limitaciones actuales

- La clave 80 (items) no se remapea al importar objetos: si el nivel de
  destino ya usa los mismos Item IDs, se mezclan.
- No hay disparador de entrada: la web indica «lánzalo con un Spawn/Touch/On
  Start»; el conversor no lo genera.
- `,` (entrada) no tiene equivalente con Pickup/Count/Spawn.
- La salida `.` depende del Item Display (objeto 1615 en los datos, sin
  verificar).
- Límites de grupos e items sin verificar (el grupo más alto observado en Future Funk 2 es 999).
