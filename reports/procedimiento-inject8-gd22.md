# Procedimiento inject8 · Instant Count, Activate Group y Pickup en GD 2.2

Fecha: 2026-12-10 · Batería `inject8` de `trigger_test` · Nivel INJECT7 (vacío).

## Por qué

Lo que le falta al conversor Brainfuck en 2.2 (ver `fase4-resultados-inject7-gd22.md`):

1. Comparar «mayor que» y «menor que» para los bucles. Inventario del guardado del usuario: 458
   Instant Count (1811) con la clave 88 = 1 (373), = 2 (39) o sin 88 (46). Hipótesis: sin 88 =
   igual; 1 y 2 = mayor y menor, en un orden desconocido.
2. Que «Activate Group» (56=1) de un Instant Count **ejecute** los triggers Spawn Triggered del
   grupo objetivo.
3. Qué casilla del Pickup corresponde a 449 y a 139 (Override, Multiply, Divide…). En el guardado:
   449=1 en los Pickup de «IMPORTER TEST»; 139=1 + 449=1 en «Unnamed 5».

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject8/CCLocalLevels.dat` (= secundario; copia para restaurar) | `0cc0085f4a24cf5242b26c15cd46c19fac47c2c3c4de81eee2a0fd35f591bc16` |
| `output/CCLocalLevels_22_inject8.dat` (106/106 comprobaciones; 27 objetos) | `d4de5853233ba2faf044a801991f4ac53a1f8ee62b972f8f9d46a35d49ce801a` |

## Casos (item 11 = 2 desde x=300; item 12 = 0)

| Bloque | Instant Count | Si «sin 88 = igual, 1 = mayor, 2 = menor» | Si «1 = menor, 2 = mayor» |
|---|---|---|---|
| G | item 11 (2) vs 1, sin 88 | se queda | se queda |
| H | item 11 (2) vs 1, 88=1 | desaparece | se queda |
| I | item 11 (2) vs 1, 88=2 | se queda | desaparece |
| J | item 12 (0) vs 0, sin 88 | **desaparece** | **desaparece** |
| K | item 12 (0) vs 1, 88=1 | se queda | desaparece |
| L | item 12 (0) vs 1, 88=2 | desaparece | se queda |

- **J es el control de Activate Group**: si J no desaparece, Activate Group no ejecuta los triggers
  Spawn Triggered (o «sin 88» no es «igual») y el resto de casos no se puede interpretar.
- Cualquier otro patrón invalida la hipótesis y se anota tal cual.
- **Q (editor):** dos Pickup en x=3300 (449=1) y x=3360 (139=1) que no se ejecutan (grupo 99,
  que nadie lanza). En Edit Object: ¿qué casillas aparecen marcadas?

## Pasos

Los de inject7: instalar sobre `CCLocalLevels.dat` con autorización (comprobando que el activo es
`0cc0085f…`), el usuario mira el editor y juega en modo normal, cierra GD, Claude guarda la
evidencia sin sobrescribir y restaura los dos archivos desde `output/gd22-antes-inject8/` con
autorización.
