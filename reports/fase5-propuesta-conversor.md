# Fase 5 · Conversor Brainfuck: dependencias, evidencia y propuesta de corrección

Fecha: 2026-12-10 · Rama `audit-and-hardening` · **`converter.py`, `gd_objects.py` y
`level_builder.py` no se han modificado.** Actualiza `fase5-brainfuck-analisis.md` con lo
aprendido en inject4–6.

## 1. Qué triggers usa el flujo Brainfuck

La web (`gd-brainfuck-web/src/gd.js`) solo genera **Pickup, Count y Spawn**:

| Instrucción BF | JSON de la web | Necesita en GD |
|---|---|---|
| `+` `-` (n veces) | Pickup `item += n` | Pickup |
| `[-]`, valores iniciales, `,` | Pickup `override` (`item = n`) | **no existe en el Pickup de 2.1** (captura inject5: solo Item ID, Count, Touch/Spawn Triggered) |
| paso siguiente | Spawn `target`, `delay = tick` (0.02 s) | Spawn con delay |
| `[` `]` | Count `item` `mode` (larger/smaller/equals) `target` (valor) → `spawn` (grupo) | comparación: **Instant Count (1811)**; el Count (1611) de 2.1 no tiene modo (captura T5) |
| envoltura 8 bits | Count > 255 / < 0 + Pickup ∓256 | ídem |
| `.` | solo nota (Item Display) | objeto contador, sin verificar |
| inicio | `entryGroup` | un Spawn que se active al pasar (no lo genera nadie) |

**Toggle y Move no los usa el programa.** En las pruebas sirven solo para ver efectos (que un
bloque desaparezca o se mueva). Todos los triggers del programa deben estar en su grupo (57),
ser «Spawn Triggered» (62) y poder repetirse (Multi Trigger) para los bucles.

## 2. Evidencia por comportamiento

| Comportamiento | Estado | Evidencia |
|---|---|---|
| GD carga y conserva Pickup, Count, Spawn, Toggle, Move escritos por el importador | **verificado** | inject5 (Save and Exit, 19/19 idénticos) |
| 51 → grupo objetivo; 57 → grupo propio; 62 → Spawn Triggered; 80 → Item ID; 77 → Count / Target Count | **verificado en el editor** | inject5 (Edit Object), inject6 (Edit Group) |
| Spawn sin 63 → Delay 0 | verificado en el editor | inject5 T3 |
| 63 = delay en segundos | formato observado (`63,0.02`, `63,3.25781` creado por el usuario) | sin ver el campo con valor |
| El Pickup de 2.1 no tiene override | **verificado en el editor** (no aparece la opción) | captura inject5 T4 |
| El Count de 2.1 no tiene modo de comparación | **verificado en el editor** | captura inject5 T5/T6 |
| Instant Count (1811): claves y valores del modo (88: 1/2 en Future Funk 2) | hipótesis | BF KEYS REF C1–C3 pendiente |
| 87 = Multi Trigger | hipótesis (87 aparece con 62 en triggers reales) | BF KEYS REF E2 pendiente |
| 56 = Activate Group | visto **desmarcado** sin 56; 56=1 sin ver | — |
| Un trigger se activa al pasar el jugador por su X | sin verificar | inject6 (falta jugar) |
| Spawn ejecuta los triggers «Spawn Triggered» de su grupo | sin verificar | inject6 caso C |
| Pickup suma; Count/Instant Count comparan y actúan sobre 51 | sin verificar | inject6 casos D/E |
| Un Instant Count con Activate Group **ejecuta** los triggers Spawn Triggered del grupo (y no solo lo activa) | sin verificar — **decide la arquitectura** | — |
| Orden de ejecución dentro de un grupo | sin verificar (y GD reordena por secciones de 100 de X al guardar) | — |

## 3. Errores y limitaciones encontrados

### En `converter.py` (no corregidos; cubiertos por pruebas `expectedFailure`)

1. **Count:** pone en 51 el `target` del JSON, que es el **valor de comparación** (0 o 255), no
   el grupo; en el ejemplo, 11 de 15 Count salen con `51,0`. El grupo a lanzar (`spawn`) se pierde.
2. **Sin grupo propio:** ignora `group` → ningún trigger lleva 57; la cadena de Spawn no puede
   funcionar.
3. **Sin 62 ni 36:** todos los triggers se activarían al pasar el jugador por su X; están en una
   rejilla desde x = 0, así que se ejecutarían todos al empezar, en orden de columnas.
4. **`mode` ignorado:** larger/smaller se convierten en un Count (1611), que no compara.
5. **`override` ignorado:** `item = n` se convierte en `item += n`.
6. **Sin Spawn de entrada.**
7. `104` (Multi Activate) se escribe con `multi`, sin verificar.

### En el importador (fuera del conversor)

| Problema | Impacto | Estado |
|---|---|---|
| Aviso de `import-bf` citaba GD 2.2 y una fase antigua | información engañosa | **corregido** (texto; test ajustado) |
| JSON incompleto → «Error: 'item'» | mensaje poco claro | **propuesto**: `bf_proposal.validate_document` da mensajes por campo |
| Grupos > 999 no se avisan para 2.1 (la web avisa > 9999) | el nivel podría no funcionar | **propuesto** en la validación |
| Los triggers convertidos no tienen 57 → el detector de conflictos de grupos no ve los grupos del programa | colisiones con grupos del nivel de destino | se resolverá al añadir 57 |
| La clave 80 no se renumera | items del programa mezclados con los del nivel | limitación documentada |
| Orden dentro de un grupo | GD reordena por X al guardar | la propuesta coloca los triggers con X creciente en orden de programa |

## 4. Propuesta (`gd_brainfuck_importer/bf_proposal.py`, NO conectada)

- `validate_document`: contrato del JSON de la web (campos por tipo, tipos, modos, grupos 1–999,
  `entryGroup`), con mensajes explícitos.
- `propose(document, assumptions)`: traducción con:
  - todos los triggers con `57 = group`, `62,1`, `36,1`; X creciente en orden de programa;
  - Pickup → `80`, `77` (omitido si 0, como hace GD);
  - Spawn → `51 = target`, `63 = delay` (si > 0);
  - Count → Instant Count `1811`: `80`, `77 = target`, `51 = spawn`, `56,1`, modo según
    hipótesis;
  - `override` → solo si es una asignación inicial en el grupo de entrada (los items empiezan en
    0) se traduce como suma; si no, **bloqueo**;
  - Spawn de entrada `1268` en x = 45, sin 62, `51 = entryGroup`.
  - **Bloquea** (no genera objetos) mientras falten: 87 (Multi Trigger), los valores del modo del
    Instant Count y la verificación de que Activate Group ejecuta los triggers del grupo.
- `simulate_web`: port del simulador de la web. `simulate_gd`: interpreta los objetos GD con las
  hipótesis.

### Resultados en simulación (no en el juego)

| Prueba | Resultado |
|---|---|
| Ejemplo de la web sin hipótesis | bloqueado por 3 motivos; 0 objetos |
| Programa «+» | traducido solo con claves verificadas en el editor |
| Ejemplo con todas las hipótesis aceptadas | mismo resultado que la web: `a=3, b=4, c=7`, 68 eventos |
| Ídem sin Multi Trigger | resultado distinto (`c=1`): sin 87 los bucles se rompen |

## 5. Pruebas añadidas (`tests/test_bf_proposal.py`, 15)

- Validación (ejemplo válido, campos que faltan, modo inválido, grupo > 999, sin `entryGroup`).
- Propuesta (bloqueos, «+» con claves verificadas, overrides, claves permitidas, 36/57/62, X
  creciente invariante al orden de GD, 51 nunca 0).
- Simulación (port de la web, equivalencia con hipótesis, rotura sin 87).
- **Contrato del conversor actual:** 4 `expectedFailure` (Count → 51 = spawn; 57 = group;
  62 y 36; comparaciones con un trigger que compare). Al corregir `converter.py` pasarán y avisarán.

## 6. Qué falta para dar por terminado el importador

1. Comportamiento básico verificado al jugar (inject6: ya preparado).
2. Claves de Instant Count (modo), Multi Trigger y Activate Group (BF KEYS REF C, E y B2).
3. Verificar que un Instant Count con Activate Group ejecuta los triggers del grupo; si no, buscar
   otra construcción (p. ej., otro trigger que sí ejecute) antes de tocar el conversor.
4. Con 1–3: conectar la propuesta en lugar de `converter.py` (con autorización), quitar los
   `expectedFailure` y probar en GD programas mínimos con salida visible (`+`, `+[-]`, `++>+++[<+>-]`)
   comparando con el simulador.
5. Salida `.` (Item Display) y entrada `,`: sin solución verificada en 2.1.
6. Renumerar items (80) y grupos del programa frente al nivel de destino.
