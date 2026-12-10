# Procedimiento inject9 · Multi Trigger y Override en GD 2.2

Fecha: 2026-12-10 · Batería `inject9` de `trigger_test` · Nivel INJECT7 (vacío).

## Por qué

Tras inject7 e inject8 faltan dos piezas para el conversor Brainfuck en 2.2:

1. **Multi Trigger (87):** un bucle ejecuta varias veces los mismos triggers. En el guardado del
   usuario, 87=1 aparece junto a 62=1 en triggers de bucles («WHAT 2»). Sin verificar.
2. **Override (139) del Pickup:** visto en el editor (inject8 Q); falta comprobar que fija el
   valor en vez de sumar.

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject9/CCLocalLevels.dat` = `CCLocalLevels2.dat` (copia para restaurar) | `bce54a33f6909b445afc18f73c3bb904ba00a1601e629f92cbc255d0f678d627` |
| `output/CCLocalLevels_22_inject9.dat` (106/106; 30 objetos) | `5c7634e870b5db8a913c65236586e94eca3381c1b782e715baea2c4bc60a6c60` |

## Casos y resultado esperado

| Bloque | Qué hace | Si 87 = repetir y 139 = fijar |
|---|---|---|
| M | bucle con 87: item 13 += 1 cada 0.1 s mientras < 3; al llegar a 3 → M | desaparece (≈ 0.3 s tras x=450) |
| O | detector de exceso: item 13 > 3 → O | se queda |
| N | el mismo bucle sin 87 (control) | se queda (el Pickup solo actúa una vez: item 14 = 1) |
| P | item 15 = 5; Pickup Override Count 2; item 15 = 2 → P | desaparece |
| R | item 15 = 7 (si Override sumara) → R | se queda |

Otros patrones se anotan tal cual. Si N también desaparece, en 2.2 los triggers lanzados se
repiten sin 87.

## Pasos

Como inject8: no abrir GD hasta confirmar la instalación; instalar sobre `CCLocalLevels.dat` con
autorización (comprobando `bce54a33…`); jugar en modo normal y anotar M, O, N, P, R; cerrar GD;
evidencia sin sobrescribir; restaurar los dos archivos desde `output/gd22-antes-inject9/`.
