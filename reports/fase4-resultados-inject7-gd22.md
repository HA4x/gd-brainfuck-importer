# Resultados de inject7 · primera prueba en GD 2.2 (Windows 11, Steam)

Fecha: 2026-12-10 · Procedimiento: `procedimiento-inject7-gd22.md` · Batería: la de inject6 (19 objetos).

## Archivos

| Archivo | SHA-256 |
|---|---|
| `output/gd22-antes-inject7b/CCLocalLevels.dat` (= secundario; copia para restaurar) | `0cc0085f4a24cf5242b26c15cd46c19fac47c2c3c4de81eee2a0fd35f591bc16` |
| `output/CCLocalLevels_22_inject7.dat` (instalado sobre el principal; 106/106 comprobaciones) | `971b43d5ce78d196f10a8e8ae8e9c7311d10d40d73ef9e3f0181d7573ef94ef6` |
| `output/gd22-despues-inject7/CCLocalLevels.dat` = `CCLocalLevels2.dat` (escritos por GD) | `757e949bb1f2af120a41d328982bfbc3142f3fc0b6f0f7ddae9af1ddd7a1f065` |

Comparación: `output/gd22-despues-inject7.compare.md`.

## Editor de GD 2.2 (lectura del usuario)

| Trigger | Visto | Estado |
|---|---|---|
| Toggle T1 | Group ID 1, «Activate Group» desmarcado | igual que 2.1 → **visto en el editor 2.2** |
| Move | correcto (Target 2, Move Y 20, 0.5 s) | ídem |
| Pickup | correcto (Item 7, Count 3); opciones nuevas: **Multiply, Divide, Override**, Touch Trigger, Spawn Trigger (casillas) | ídem; claves de las nuevas: **sin identificar** |
| Count | correcto (Item 7, Target Count 3, Target ID 5); opciones: Multi Activate, Activate Group, Touch Trigger, Spawn Trigger | ídem; **sin modo de comparación** |

## Jugando en modo normal (observación del usuario)

| Caso | Observado | Conclusión |
|---|---|---|
| A · Toggle 51=1 sin 56 | A desaparece | **verificado jugando**: Toggle sin Activate Group apaga el grupo |
| B · Move 29=60 (Move Y 20), 0.5 s | B sube | **verificado jugando**: Move Y positivo = arriba (cantidad no medida) |
| C · Spawn 51=3 → Toggle 62=1 (x=4200) → C | C desaparece **al final** | **inesperado**: el Toggle actuó al llegar el jugador a x=4200, no al lanzarlo el Spawn (x=1350) |
| D · Pickup item 7 +3; Count item 7 = 3 → grupo 5 | D desaparece | **verificado jugando**: Pickup suma y Count salta al alcanzar el valor |
| E · Count item 8 (control) | se queda | control correcto: el Count depende de su item |
| F · bloque sin grupo (control) | se queda | control correcto |

## Archivo escrito por GD 2.2

- 19/19 objetos, mismo orden, datos del editor iguales; los otros 95 niveles idénticos.
- **Única diferencia: GD 2.2 añade la clave 155 a todos los objetos** (aquí: triggers 155=1,
  bloques 155=2, etiquetas 155=3). En «IMPORTER TEST», creado por el usuario, los bloques llevan
  155=1 y los triggers 155=2: no es el tipo de objeto. Significado **sin identificar**; el
  importador no la escribe y GD la añade al guardar.
- **El Toggle final conserva `62,1`** (`1,1049,2,4200,3,15,57,3,155,1,62,1,36,1,51,4`): la clave
  no se perdió.
- GD escribió los dos archivos iguales (`757e949b…`), y `k48 = 19`.

## Caso C: pendiente

Como 62 se conserva, la hipótesis «62 no se guarda» queda descartada en el archivo. Quedan:
1. En 2.2, 62 no corresponde a «Spawn Triggered» del Toggle (o hace falta otra clave), y el
   Toggle se activó al pasar el jugador.
2. El Spawn (`1,1268,…,51,3`) no lanzó el grupo 3.

**Editor de 2.2 (usuario):** el Toggle final tiene «Spawn Triggered» marcado, Group ID 4, y está
en el grupo 3. La hipótesis 1 queda descartada: el objeto es exactamente el previsto (62, 57 y 51
vistos en el editor de 2.2).

**Aclarado jugando (modo práctica):** C desaparece **justo antes de que el jugador llegue a él**, es
decir, al pasar por el Spawn (x=1350; C está en x=1500). «Al final» se refería a eso, no al final
del nivel. **Caso C verificado jugando:** el Spawn lanza el grupo 3 y el Toggle «Spawn Triggered»
de ese grupo se ejecuta aunque esté mucho más adelante (x=4200).

## Resumen: los 6 casos verificados jugando en GD 2.2

Toggle (apaga), Move (Y positivo = arriba), Spawn → trigger «Spawn Triggered» de otro grupo,
Pickup (suma) → Count (salta al alcanzar el valor), y los dos controles.

## Lo que significa para Brainfuck

- Pickup y Count encadenados funcionan: la base para modificar y comprobar celdas.
- El Pickup de 2.2 tiene Override: el bloqueo «override» de 2.1 desaparece en 2.2 (falta la clave).
- El Count no compara mayor/menor: los bucles necesitan otro trigger (por probar en 2.2).
- **El encadenado con Spawn, base del programa, funciona** (caso C): un trigger «Spawn Triggered»
  se ejecuta cuando lo lanza un Spawn, esté donde esté en el nivel.
