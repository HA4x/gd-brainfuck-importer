# Fase 4 · Triggers y referencias en GD 2.2 (resumen)

Fuentes (solo lectura):

- `CCLocalLevels_backup.dat (GD 2.2, referencia)`

## Referencias 51/71 a grupos existentes (todos los niveles)

«Existe» = el valor aparece en la clave 57 de algún objeto del mismo nivel.

| Trigger | Clave | Con la clave | Valor 0 | Apunta a un grupo existente | Valores que no existen |
|---|---|---|---|---|---|
| Move (901) | 51 | 12456 | 2 | 11541/12454 (92.7 %) | 2147483647×146, 44×102, 43×99, 9999×73, 895×23, 896×23 |
| Pulse (1006) | 51 | 10251 | 2 | 7813/10249 (76.2 %) | 1000×941, 1004×332, 1002×135, 1001×69, 1009×39, 792×37 |
| Alpha (1007) | 51 | 4287 | 1 | 4078/4286 (95.1 %) | 188×9, 189×9, 16×7, 17×7, 18×7, 22×6 |
| Toggle (1049) | 51 | 3907 | 8 | 3671/3899 (94.2 %) | 201×160, 579×4, 895×3, 896×3, 312×3, 181×3 |
| Rotate (1346) | 51 | 1060 | 0 | 1011/1060 (95.4 %) | 129×6, 150×6, 151×6, 152×6, 9×3, 122×3 |
| Rotate (1346) | 71 | 1048 | 142 | 860/906 (94.9 %) | 130×6, 134×6, 10×3, 123×3, 24×3, 159×3 |
| Spawn (1268) | 51 | 611 | 0 | 611/611 (100.0 %) | — |
| Instant Count (1811) | 51 | 458 | 0 | 458/458 (100.0 %) | — |
| Follow (1347) | 51 | 341 | 0 | 341/341 (100.0 %) | — |
| Follow (1347) | 71 | 341 | 0 | 341/341 (100.0 %) | — |
| Move (901) | 71 | 292 | 0 | 292/292 (100.0 %) | — |
| Stop (1616) | 51 | 222 | 0 | 221/222 (99.5 %) | 12×1 |
| Count (1611) | 51 | 137 | 0 | 136/137 (99.3 %) | 4×1 |
| Follow Player Y (1814) | 51 | 102 | 0 | 102/102 (100.0 %) | — |
| Collision (1815) | 51 | 75 | 0 | 75/75 (100.0 %) | — |
| Animate (1585) | 51 | 45 | 0 | 45/45 (100.0 %) | — |
| On Death (1812) | 51 | 28 | 0 | 22/28 (78.6 %) | 555×3, 501×3 |
| Touch (1595) | 51 | 22 | 1 | 21/21 (100.0 %) | — |
| Static Camera (1914) | 71 | 9 | 0 | 7/9 (77.8 %) | 21×2 |
| Scale (2067) | 51 | 9 | 0 | 9/9 (100.0 %) | — |
| Scale (2067) | 71 | 9 | 0 | 9/9 (100.0 %) | — |

Azar por nivel (fracción de 1..máx. que es grupo existente): mínimo 0.0 %, máximo 100.0 %. Si es alto, una coincidencia alta no distingue la hipótesis del azar.
