# Fase 4 · Auditoría de inject5 (prueba mínima de triggers)

Fecha: 2026-12-10 · Archivo: `output/CCLocalLevels_21_inject5.dat`
SHA-256 real (y de su `.sha256`): `a9ce47f24c211cbd8f203a056f8d7f38a2ee959438acf954fb808d0ea67ebff4`

> La SHA-256 que figura en el mensaje del usuario (`…808d0dea67ebff`) no coincide con la del
> archivo (`…808d0ea67ebff4`). El archivo coincide con su `.sha256` del 10-12 a las 12:23, así que
> parece un error al copiar el valor. Conviene comprobarla con `sha256sum -c` antes de usarlo.

## 1. Comprobaciones hechas en esta auditoría (sin el juego)

- 13/13 comprobaciones automáticas al generarlo; `dat_cli check`: formato nativo, 0 problemas.
- Cada trigger tiene la forma de los que escribe GD 2.1:

| Trigger de inject5 | Forma real comparable |
|---|---|
| Count `1,1611,…,36,1,51,5,80,7,77,3` | brainfcktest (creado por el usuario en GD): `1,1611,…,36,1,51,3,80,5,77,5` |
| Pickup `1,1817,…,36,1,80,7,77,3` | brainfcktest: `1,1817,…,36,1,80,2,77,5` |
| Spawn `1,1268,…,36,1,51,3` | brainfcktest: `1,1268,…,36,1,51,1,63,3.25781` (63 está en 74/150 Spawn de Future Funk 2) |
| Toggle `1,1049,…,36,1,51,1` | Future Funk 2: 441/781 Toggle sin 56; los 49 con 62 también tienen 57 |
| Move `…,36,1,51,2,28,0,29,60,10,0.5,30,0,85,2` | Future Funk 2: forma `36,51,28,29,10,30,85` en las 4 formas más comunes |

- Cada grupo objetivo tiene un único dueño y no hay posiciones repetidas (test automático).
- Lo aprendido con inject4 **no** afecta a inject5: no usa `22` en el ID 1, y el orden por
  secciones de GD (si se guarda) mantiene el Count (x = 280, sección 2) antes que el Pickup (x = 300,
  sección 3).

## 2. Qué pretende verificar cada caso y qué queda ambiguo

| Caso | Hipótesis que se ponen a prueba juntas | Resultado claro | Ambigüedad |
|---|---|---|---|
| A · Toggle | 51 = grupo; 57 = grupo del bloque; Toggle sin 56 = desactivar; se activa al pasar por su X | A desaparece al pasar x ≈ 300 | Si A **no** desaparece no se sabe si falla 51/57 o si «sin 56» significa activar (A ya está visible) |
| B · Move | 51, 57; 28/29 = desplazamiento; 10 = duración | B se mueve | Las unidades (¿60 = 2 bloques?) y el sentido solo se describen, no se suponen |
| C · Spawn | Spawn lanza 51; 62 = el Toggle de x = 3000 no se activa al pasar, solo por Spawn; Toggle sin 56 = desactivar | C ya no está al aparecer en pantalla | Si C sigue: puede fallar el Spawn, el 62 o el sentido del Toggle (este último se ve en A) |
| D · Pickup + Count | Pickup suma 77 al item 80; Count compara el item 80 con 77 y actúa sobre 51; Count sin 56 = desactivar; el Count escucha cambios posteriores a su activación | D desaparece al pasar x ≈ 300 | Si D no desaparece no se distingue entre Pickup, Count, sentido de 56 y «escucha» del Count; no hay forma de ver el valor del item |
| E · control de D | el Count depende del item | E no cambia | Si E también desaparece, el Count no depende del item (o actúa al activarse) |
| F · control | nada afecta a objetos sin grupo | F no cambia | — |

Dependencias entre casos: A es el control del sentido del Toggle para C; D y E se interpretan
juntos. B es el único caso cuyo efecto no depende del sentido de 56.

## 3. Evidencia que falta (y cómo obtenerla sin cambiar inject5)

1. **Correspondencia clave → campo del editor.** Antes de jugar, abrir cada trigger con Edit
   Object y anotar lo que muestra (Target Group ID, Item ID, Count/Target Count, Move X/Y, Move Time,
   Spawn Triggered, Multi Trigger, Activate Group, Delay). Es la evidencia más directa de qué clave
   es qué campo, independiente del comportamiento.
2. **Normalización de triggers.** Con «Save and Exit» después de esa inspección, GD reescribe los
   triggers; `import_check compare` dirá si añade, quita o normaliza claves (como `22` en inject4).
3. **Valor del item.** inject5 no muestra el valor del item 7. Un contador visible (Item Display)
   resolvería la ambigüedad de D, pero su ID no está verificado (1615 aparece con la clave 80 en
   Future Funk 2): se propone para una prueba posterior, no se añade ahora.
4. **Sentido de 56.** Si A no desaparece, la siguiente prueba debería incluir un Toggle con `56,1`
   sobre un grupo desactivado previamente.

## 4. Conclusión

inject5 es válido y se puede usar tal cual: cada caso tiene un control y las formas de los
triggers coinciden con las que escribe GD 2.1. No hace falta regenerarlo. Para que el resultado
sea interpretable, el procedimiento debe incluir la inspección en el editor (punto 3.1) y el
archivo guardado (3.2), además de jugar el nivel.
