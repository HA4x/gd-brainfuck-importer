# Fase 1 · Comparación de inject3 con lo que guardó Geometry Dash 2.1

Fecha: 2026-12-10 · Rama: `audit-and-hardening` · Código: commit `b8cec62`

## Archivos

| Archivo | SHA-256 | Quién lo escribió |
|---|---|---|
| `output/CCLocalLevels_21_inject3.dat` | `72ae1935b4577804693b38b40d7f00eebcb9d0c731002c382431e0ab9a3fdd43` | importador |
| `output/CCLocalLevels_after_inject3.dat` | `889327c8e740a97a196ad3bba26724393b007a18a2ef5f95fbccb86372db3c72` | GD 2.1, tras abrir el nivel y usar **Save and Exit** |
| `output/CCLocalLevels_after_inject2.dat` | `bd363ad173beb3869f8e87c64fade1b758df76db55b2b62a61086714f8aca68d` | GD 2.1, tras abrir y salir sin guardar |
| `backups_test/CCLocalLevels_after_inject1.dat` | (copia del usuario) | GD 2.1, tras cargar inject1 |

Orden ejecutada:

```bash
python3 -m gd_brainfuck_importer.import_check compare \
  --expected output/CCLocalLevels_21_inject3.dat \
  --evidence output/CCLocalLevels_after_inject3.dat \
  --target-level "BF IMPORT TEST 21" \
  --report output/CCLocalLevels_after_inject3.compare.md
```

## Resultado objeto a objeto

- Objetos encontrados: **11/11**, ninguno de más, **mismo orden**.
- Datos del editor del nivel: iguales.
- Otros niveles («brainfcktest», «Future Funk 2»): **idénticos byte a byte**.

| # | ID | Propiedad probada | Texto idéntico | Diferencias |
|---|---|---|---|---|
| 1 | 1 | control | sí | — |
| 2 | 216 | rotación y escala | no | `108: 37→1` |
| 3 | 1220 | varios grupos | no | `108: 29→2` |
| 4 | 216 | dos canales de color | sí (`108=3` se mantuvo) | — |
| 5 | 1011 | HSV | sí | — |
| 6 | 1270 | volteo X | sí (`108=3` se mantuvo) | — |
| 7 | 1011 | volteo Y | sí | — |
| 8 | 211 | capas | sí | — |
| 9 | 657 | capa de editor 2 | sí | — |
| 10 | 914 | texto | sí | — |
| 11 | 1292 | claves 103/108 | no | `108: 33→4` |

### Qué se conserva

GD volvió a escribir los 11 objetos con su propio serializador y conservó **exactamente**
(mismas claves, mismo orden, mismos valores) todas las propiedades excepto `108`:
`1, 2, 3, 4, 5, 6, 20, 21, 22, 24, 25, 31, 32, 41, 43, 57, 61, 64, 67, 103`.
Incluye posiciones con media casilla (`532.5`, `1012.5`), escalas decimales (`0.75`, `0.5`),
grupos con punto (`10.31`, `2.4`), HSV (`0a1a0.7a0a0`), valores negativos (`25,-11`) y texto
en base64 (`cg==`).

Esto demuestra que **el formato que escribe el importador es estable** en GD 2.1 (GD lo lee
y lo vuelve a escribir igual). **No** demuestra el significado de esas claves: solo que sus
valores se conservan. El usuario confirmó visualmente que los 11 objetos se ven en el juego.

### Qué se modifica: la clave 108

GD renumeró `108` en orden de aparición: `37→1`, `29→2`, `3→3`, `33→4`. Los objetos 4 y 6
compartían `108=3` (en el origen pertenecían al mismo conjunto) y siguieron compartiéndolo.

Evidencia adicional en «Future Funk 2» (creado con GD 2.1): 19 504 objetos tienen `108`, con
5 996 valores distintos que ocupan exactamente el rango 1–5 996 (numeración compacta), y los
objetos que comparten valor están juntos (p. ej. `108=37`: 4 objetos con X entre 975 y 981.5).

**Conclusión (hipótesis con evidencia fuerte):** `108` es un identificador de conjunto de
objetos enlazados, propio de cada nivel. Su valor absoluto no importa; solo importa qué
objetos lo comparten. GD lo compacta al guardar.

**Fallo del importador:** al copiar `108` tal cual, un objeto importado puede quedar
**enlazado por error** con objetos del nivel de destino que usen el mismo número.
→ Se corrige en la fase 2.

### Metadatos del nivel que escribió GD

| Clave | Antes | Después | Interpretación (hipótesis) |
|---|---|---|---|
| `k48` | — | `11` | número de objetos (coincide: 11) |
| `k80` | — | `12` | posiblemente tiempo en el editor |
| `k72` | — | `<t/>` | desconocida |
| `kI1`, `kI2`, `kI3` | `0`, `36`, `1` | `-728.625`, `27.825`, `0.6` | posiblemente cámara del editor (X, Y, zoom) |

`k48` coincide con el número de objetos tras «Save and Exit» en 2.1 (inject2: 1, inject3: 11,
brainfcktest: 3), pero en «Future Funk 2» vale 115 400 con 115 396 objetos y en guardados
de 2.2 hay muchas diferencias. **No se modifica** desde el importador: GD lo actualiza solo.

## Pruebas anteriores

- **inject1** (cabecera XML de ElementTree): GD 2.1 también lo cargó; escribió `k48=1`,
  `k80=6`; los otros niveles, idénticos.
- **inject2** (cabecera de GD): cargado; objeto conservado; otros niveles idénticos.

## Estado

| Aspecto | Estado |
|---|---|
| GD 2.1 carga archivos escritos por el importador | **verificado en el juego** (inject1, 2, 3) |
| Importar varios objetos conservando ID, posición, orden y valores | **verificado en el juego** (inject3) |
| Otros niveles intactos tras cargar/guardar en GD | **verificado** (inject1, 2, 3) |
| Significado de 6, 21, 22, 32, 57… | hipótesis (valores conservados, significado sin probar) |
| `108` = ID de enlace por nivel | hipótesis con evidencia fuerte |
