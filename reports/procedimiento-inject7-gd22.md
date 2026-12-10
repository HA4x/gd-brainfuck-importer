# Procedimiento inject7 · primera prueba en GD 2.2 (Windows 11, Steam)

Fecha: 2026-12-10 · Rama `audit-and-hardening`

## Por qué

Desde el 2026-12-10 el objetivo es **GD 2.2** (el usuario juega en 2.2 y su guardado contiene su
progreso). Todo lo verificado en GD 2.1 (inject3–6, Linux) es referencia: hay que comprobarlo de
nuevo en 2.2. inject7 usa **la misma batería que inject6** (19 objetos: Toggle, Move, Spawn,
Pickup, Count, bloques A–F con etiquetas), así que los resultados son comparables con 2.1.

## El guardado de 2.2 (copia `output/gd22-windows-original/`, solo lectura)

| Archivo | SHA-256 |
|---|---|
| `CCLocalLevels.dat` = `CCLocalLevels2.dat` | `56f8d69da67d6f4b44793efb38ea49cafa50467ec6f1ea0b6b5f9f12d169f8d3` |
| `CCGameManager.dat` | `16f48edc632710efaec946924ec96e22c9ff205880ef62129fa5055967eddfb3` |
| `CCGameManager2.dat` | `20298f5700f1ff8f9bebc2aba1f17651539b2abafdb987caeb115203e66c02f9` |

- 95 niveles; `LLM_02 = 51` (en 2.1 era 34).
- Tres niveles que el importador no puede leer, sin estar dañados:
  - `k_15` «Lobotomy 8o» y `k_77` «Unnamed 1»: `k4` vacío (nunca abiertos).
  - `k_91` «Unnamed 0»: `k4` en **texto plano sin comprimir** (`1,1817,2,0,3,0,…;`, 104
    caracteres), probablemente de una importación antigua. GD lo conserva. El importador debe
    dejarlo intacto (se comprobará en la construcción).
- «IMPORTER TEST» tiene 14 triggers del usuario (grupos 2 y 7, item 1; claves 155, 449, 107 propias
  de 2.2, sin interpretar). No se usa: `trigger_test` exige un nivel vacío para no mezclar
  observaciones (probado: rechaza «IMPORTER TEST»).
- `CCGameManager*.dat` (progreso) **nunca** se modifican.

## Pasos

0. **Usuario, en GD 2.2:** crear un nivel nuevo y vacío llamado `INJECT7` (Create → «+» →
   renombrar → volver al menú; no hace falta colocar nada), salir de GD por completo.
1. **Claude:** comprobar que GD está cerrado; copia nueva de los cuatro archivos a
   `output/gd22-antes-inject7/` (sin sobrescribir), SHA-256, manifiesto de solo lectura; confirmar
   que el único cambio respecto a la copia original es el nivel `INJECT7` (y lo que GD reescriba).
2. **Claude:** construir `output/CCLocalLevels_22_inject7.dat` desde esa copia con
   `trigger_test build --suite inject6 --target-level INJECT7`, con todas las comprobaciones
   automáticas (resto de niveles idénticos, `k_91` incluido).
3. **Con autorización del usuario:** instalar sobre `CCLocalLevels.dat` (no sobre el secundario),
   verificando SHA-256 antes y después.
4. **Usuario:** abrir GD, Edit Object/Edit Group de los triggers y bloques (anotar campos), y
   **jugar el nivel en modo normal** anotando qué hace cada bloque A–F; salir con «Save and Exit»
   si se abre el editor; cerrar GD.
5. **Claude:** copiar como evidencia los dos `CCLocalLevels*.dat`, comparar con inject7.
6. **Con autorización:** restaurar la copia del paso 1 en **los dos** archivos.

## Qué se espera aprender

- Si la correspondencia clave → campo de 2.1 (51, 57, 62, 80, 77, 28/29 ×3, 10, 30, 63) se mantiene.
- **El comportamiento al jugar**, que sigue sin verificar en ninguna versión.
- Qué opciones nuevas muestran Pickup y Count en 2.2 (para el conversor Brainfuck).
