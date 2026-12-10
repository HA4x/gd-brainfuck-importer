# Fase 4 · Triggers, grupos y dependencias: análisis con datos reales

Fecha: 2026-12-10 · Rama: `audit-and-hardening` · Solo lectura sobre copias.

Datos detallados: `fase4-triggers-gd21.md` (copia de 2.1, por nivel) y
`fase4-triggers-gd22.md` (guardado de 2.2 de referencia, resumen).
Herramienta: `python -m gd_brainfuck_importer.trigger_survey`.

**Nada de este informe está verificado en el juego.** Son evidencias
estadísticas sobre lo que GD escribe; el comportamiento se verifica con la
prueba manual preparada (inject5, ver abajo).

## 1. ¿51/71 apuntan a grupos? (hipótesis del importador)

Método: para cada trigger, ¿el valor de 51/71 aparece en la clave 57 de algún
objeto del mismo nivel? Se compara con lo que daría el azar (fracción de
números 1..máx. que son grupos existentes en ese nivel).

| Guardado | Coincidencia observada (sin Pulse) | Azar | Niveles con pocos grupos (azar < 50 %) |
|---|---|---|---|
| 2.1 (copia) | 4 635/4 638 = 99.9 % | 98.2 % | sin datos (2 referencias) |
| 2.2 (referencia) | 23 851/25 305 = 94.3 % | 59.5 % | 9 574/10 798 = **88.7 %** frente a **22.5 %** |

- En «Future Funk 2» (2.1) casi todos los grupos 1–999 existen, así que la
  coincidencia **no distingue** la hipótesis del azar.
- En 2.2 la diferencia es grande: **evidencia fuerte** de que 51 (y 71 en
  Move, Rotate, Follow, Scale) contienen un grupo del nivel.
- Valores especiales vistos en 2.2: `2147483647` (146 Move) y `9999`; no se
  sabe qué significan. El importador no los remapea porque no existen como
  grupo (se informan como «grupo inexistente»).

## 2. Pulse (1006): la clave 52 — **hipótesis anterior invertida**

| Guardado | 52 | 51 es grupo existente | 51 ≥ 1000 | 51 < 1000 que no es grupo |
|---|---|---|---|---|
| 2.1 | ausente | 1 653 | 332 | 0 |
| 2.1 | `1` | **175/175** | 0 | 0 |
| 2.2 | ausente | 5 274 | 1 533 | 897 |
| 2.2 | `1` | **2 539/2 547** | 0 | 8 |

Sin 52, el 51 toma valores 1000–1009 (canales especiales) o canales usados
por las claves 21/22 de otros objetos (2.1: 1 636 de 1 653). Con 52 = 1, es
siempre (o casi) un grupo existente.

**Fallo corregido (commit de esta fase):** `group_refs` trataba 51 del Pulse
como grupo cuando NO había 52 y como canal cuando 52 = 1, justo al revés.
Consecuencias que tenía:
- Importar un Pulse de color con dependencias (activado por defecto)
  arrastraba los objetos del «grupo» con el número del canal.
- Con el remapeo de grupos (opcional) se habría cambiado un canal de color.
- Un Pulse de grupo no arrastraba su grupo ni se remapeaba.

## 3. Clave 80 (items)

En «Future Funk 2», los valores de 80 de Pickup (1817), Count (1611), Instant
Count (1811), Collision (1815) y los objetos 1614/1615/1616/1275 se solapan
(rango 1–23). Es compatible con un ID de item / bloque compartido, pero no
distingue items de bloques de colisión. **El importador no remapea 80**:
importar en un nivel que ya use los mismos números puede mezclarlos (se
documenta como limitación).

## 4. Nivel «brainfcktest» (creado por el usuario)

Tres triggers (Spawn 1268, Count 1611, Pickup 1817) que apuntan a grupos que
no existen en el nivel (no hay objetos con 57). Es coherente con una prueba
manual de los triggers del conversor; no aporta evidencia de comportamiento.

## 5. Estado

| Hipótesis | Estado |
|---|---|
| 51 = grupo objetivo (Move, Toggle, Alpha, Spawn, Stop, Count…) | evidencia estadística fuerte (2.2); **sin verificar en el juego** |
| 71 = segundo grupo (Move, Rotate, Follow) | evidencia estadística fuerte; sin verificar |
| Pulse: 51 grupo solo con 52 = 1 | evidencia fuerte (2.1 y 2.2); sin verificar |
| 80 = item ID compartido | compatible con los datos; sin verificar |
| Claves de parámetros (28/29 Move, 10 duración, 56…) | solo formato observado |

## 6. Siguiente prueba manual (preparada, no instalada)

`output/CCLocalLevels_21_inject5.dat`: triggers mínimos con efectos visibles
(ver su informe). Se generará solo con claves y valores con formato observado
en GD 2.1.
