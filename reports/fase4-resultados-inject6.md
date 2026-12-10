# Fase 4 · Resultados de inject6

Fecha: 2026-12-10 · Rama `audit-and-hardening`

## Archivos

| Archivo | SHA-256 | Origen |
|---|---|---|
| `output/CCLocalLevels_21_inject6.dat` | `30884ec21089277abe400e15face08f5e0f947a994604ac4d7c117885f32356f` | importador (instalado sobre `CCLocalLevels.dat`) |
| `output/CCLocalLevels_after_inject6.dat` (solo lectura) | `d04fed878deba45fb134b117c32ddedd6f7643d1129d4006037dcd1123b533f4` | GD 2.1, `CCLocalLevels.dat` (13:47:59) |
| `output/CCLocalLevels2_after_inject6.dat` (solo lectura) | `d04fed87…` (idéntico) | GD 2.1, `CCLocalLevels2.dat` (13:47:44) |
| `output/CCLocalLevels_after_inject6.compare.md` | — | comparación |

Durante la prueba, `CCLocalLevels2.dat` contenía inject5 (`a84b0626…`) y GD cargó inject6
(principal): segunda observación de que GD arranca con el principal cuando es válido.
Las evidencias se copiaron con `cp --update=none` y `cmp` confirmó que son idénticas a los
archivos de GD. Manifiesto `output/manifiesto_antes_inject6.sha256`: 11/11 antes y después.

## Resultados

1. **Grupo del bloque A (observación del usuario):** Edit Group del bloque A → **Group ID 1**;
   Edit Group de la letra «A» → **sin grupo**. En el archivo, el bloque es
   `1,1,2,600,3,105,57,1` y la etiqueta `1,914,2,600,3,165,31,QQ==`. **Queda verificado en el
   editor que 57 de un bloque se muestra como su grupo.** La lectura «sin grupo» de inject5
   corresponde, con toda probabilidad, a la etiqueta.
2. **Archivo guardado por GD:** 19/19 objetos con texto idéntico, mismo orden; `57` presente en
   los bloques A–E (`1, 2, 4, 5, 6`) y ausente en F, como se escribió. Otros niveles idénticos.
3. **GD no reescribió el nivel:** el `k4` es byte a byte el del importador (mismo base64 y gzip),
   sin `k48` y con `k18 = 1`; solo cambiaron `kI1/kI2/kI3` (cámara del editor, hipótesis). Es el
   mismo patrón que inject2 (salir sin guardar) y distinto de inject3–5 («Save and Exit»: GD
   reescribe el nivel, añade `k48` y ordena por secciones). Por eso esta vez **no hubo
   reordenación** y la conservación de 57 no es una nueva prueba de reescritura (ya la había en
   inject5).
4. **Los dos archivos de GD son idénticos** esta vez (en inject5 el secundario era un estado
   anterior de la sesión).

## Lo que no aporta inject6

- **No hay observaciones del juego en modo Play** (A–F). Además, `k18` no cambió (en inject5
  aumentó al jugar), así que es posible que no se jugara en modo normal. **El comportamiento de
  Toggle, Move, Spawn, Pickup y Count sigue sin verificar.**

## Estado

| Hipótesis | Estado |
|---|---|
| 57 → grupo en bloques y triggers | **verificado en el editor** (inject5 T7, inject6 bloque A) |
| GD arranca con el principal si es válido | observado 2 veces (inject5, inject6) |
| Salir sin guardar deja el `k4` intacto; «Save and Exit» lo reescribe | observado (inject2, inject6 / inject3–5) |
| Comportamiento de los triggers al jugar | **sin verificar** |

## Pendiente

- Jugar el nivel en modo normal y anotar A–F. El guardado activo **todavía contiene inject6**
  (`d04fed87…`, igual al instalado en objetos), así que se puede hacer **antes de restaurar** sin
  reinstalar nada.
- Después, restaurar BK5 en los dos archivos (procedimiento-inject6, paso 4) con autorización.

## Restauración (13:52)

Con GD cerrado, manifiesto 14/14 y las dos evidencias comprobadas con `cmp`, se copió BK5 sobre
`CCLocalLevels.dat` y `CCLocalLevels2.dat`: los dos dan `fee1fa9d…`; manifiesto 14/14 después.
Para la prueba en modo Play hay que reinstalar inject6.
