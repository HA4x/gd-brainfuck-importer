# Fase 3 · Resultados de inject4 (prueba controlada de claves de objetos)

Fecha: 2026-12-10 · Rama `audit-and-hardening`

| Archivo | SHA-256 | Quién lo escribió |
|---|---|---|
| `output/CCLocalLevels_21_inject4.dat` | `931dc245980baaf187dc82626b96dc9be6908a09015a70f8fc092c9d39a5701a` | importador |
| `output/CCLocalLevels_after_inject4.dat` | `8f4a1acf7f01f559f44266852c6e4a405f036e0d79f3a9503cea77536226083a` | GD 2.1, tras «Save and Exit» |
| `output/CCLocalLevels_after_inject4.compare.md` | — | comparación del usuario (comparador anterior) |
| `output/CCLocalLevels_after_inject4.compare-v2.md` | — | misma comparación con el comparador mejorado (`b957e17`) |

Restauración indicada por el usuario: archivo real de GD restaurado y SHA-256 verificada
(`fee1fa9d…7bcc`). No la he comprobado yo: no accedo al directorio de GD.

## 1. Hechos verificados (lectura de los archivos)

- GD 2.1 cargó el archivo y, tras «Save and Exit», escribió **58/58 objetos**, ninguno de más.
- **57/58 objetos** con texto idéntico (mismas claves, mismo orden de claves, mismos valores).
- El objeto n.º 29 (caso 15: `1,1,2,405,3,555,22,4`, bloque ID 1 con clave 22) se guardó **sin
  `22,4`**. Es el único cambio en las propiedades de un objeto.
- Se conservaron, entre otras: `6` (90, 180, -90), `5`, `4`, `32` (2, 0.5), `21` (en ID 1),
  `41`+`43` (`180a1a1a0a0`), `57` (`5`, `5.6`), `20`, `61`, `24` (-3), `25`, `64`, `67`,
  `103`, `108` (los dos objetos con `108,1` siguieron con `1`; ya era compacto).
- «brainfcktest» y «Future Funk 2»: idénticos byte a byte.
- **Orden de objetos:** 54 objetos cambian de posición. El nuevo orden es exactamente el del
  esperado agrupado por secciones de 100 unidades de X (truncando), conservando el orden original
  dentro de cada sección (ver §3).
- **Datos del editor:** GD añadió al `kS38` una entrada con `6_1004`
  (`1_255_2_255_3_255_11_255_12_255_13_255_4_-1_6_1004_7_1_15_1_18_0_8_1`). En inject3 no lo hizo.
- **Metadatos:** `k48` 58 (= número de objetos), `k80` 147, `k72` vacío, `kI1`/`kI2`/`kI3`
  (posiblemente cámara del editor).

## 2. Lo que NO verifica inject4

La columna «Observado» del informe de inject4 está vacía: **no hay observaciones visuales ni de
Edit Object/Edit Group**. Por tanto ningún significado (rotación, volteo, escala, canales, HSV,
grupos, capas, 64/67/103, 108) queda verificado; solo que GD **conserva** esos valores (y descarta
22 en el ID 1). Si se anotan las observaciones, se pueden incorporar sin repetir la prueba.

## 3. Por qué cambia el orden (investigación)

| Prueba | Resultado |
|---|---|
| inject4: orden de GD = esperado ordenado de forma estable por `int(X / 100)` | **sí** (también por (X, Y), porque los casos se generaron fila a fila; no se puede distinguir) |
| Future Funk 2 (guardado por GD 2.1): descensos de sección con ancho 100 | **0** de 115 395 pares (95 → 12 429; 105 → 11 301; solo 100, 200, 300, 400 dan 0) |
| Future Funk 2: descensos de X puro | 39 901: **no** está ordenado por X dentro de cada sección |
| Guardado de 2.2 (84 niveles): sin descensos con ancho 100 | 65/84 |
| inject3 | ya estaba en orden de secciones: GD no lo cambió |

**Conclusión (hipótesis con evidencia fuerte):** al guardar, GD 2.1 escribe los objetos agrupados
por secciones de 100 unidades de X. No es un fallo del importador ni una pérdida de datos. Si el
orden de objetos tuviera efectos en el juego (p. ej., triggers en la misma X), habría que probarlo
aparte. El importador no cambia: añadir al final es lo que hace GD al colocar objetos nuevos (el
orden por secciones aparece al guardar).

## 4. Por qué desaparece `22=4` en el bloque ID 1 (investigación, sin asignar significado)

| Evidencia | Resultado |
|---|---|
| inject4, ID 1 con `22,4` | GD lo quitó |
| inject4, ID 1 con `21,3` (caso 14) y con `21,3`+`41`+`43` (caso 16) | GD los conservó |
| inject3, ID 216 con `21,7` y `22,7` | GD conservó `22` |
| Copia de 2.1: objetos ID 1 | 363; con `21`: 361; con `22`: **0**; con `42`/`44`: 0 |
| Guardado de 2.2: objetos ID 1 | 100 169; con `21`: 13 004; con `41`/`43`: 2 176; con `22`: **0** |
| Objetos con `22` en general | 2.1: 10 610 en 106 IDs distintos; 2.2: 114 523 en 376 IDs |

**Lo que se puede afirmar:** GD 2.1 no guarda la clave `22` en el objeto ID 1, aunque la reciba;
en 100 169 + 363 objetos ID 1 reales no aparece nunca, mientras que sí la conserva en otros tipos
(216). Es coherente con que `22` solo se guarde en tipos de objeto que la admiten, pero **qué
representa `22` sigue sin verificar** (la hipótesis «canal secundario» no se ha observado en el
juego). Tampoco se sabe si GD la descarta al cargar o al guardar.

**Impacto en el importador:** ninguno al copiar objetos creados por GD (nunca traen 22 en ID 1).
Solo afecta a objetos generados a mano. No se cambia la lógica; la prueba de claves debería
anotarlo para no esperar 22 en ID 1.

## 5. Estado tras inject4

| Afirmación | Estado |
|---|---|
| GD 2.1 conserva los valores de 6, 4, 5, 32, 21, 41, 43, 57, 20, 61, 24, 25, 64, 67, 103, 108 en objetos sencillos | **verificado** (archivo guardado por GD) |
| GD 2.1 descarta 22 en el bloque ID 1 | **verificado** (un caso) + evidencia estadística |
| GD 2.1 guarda los objetos por secciones de 100 de X | evidencia fuerte, no documentada |
| Significado de cada clave | **sin verificar** (faltan observaciones) |
| Por qué GD añadió la entrada 1004 al kS38 en inject4 y no en inject3 | **desconocido** (1004 aparece en Future Funk 2 y en 62/92 niveles de 2.2) |
