# `CCLocalLevels.dat` y `CCLocalLevels2.dat` en GD 2.1: qué sabemos

Fecha: 2026-12-10 · Solo análisis de archivos ya copiados; no se ha tocado el guardado.

## Hechos observados

| Momento | `CCLocalLevels.dat` (principal) | `CCLocalLevels2.dat` (secundario) |
|---|---|---|
| Tras inject4 (GD cerrado) | `8f4a1acf…` 12:51 (después restaurado por el usuario) | `8f4a1acf…` 12:51 = idéntico a la evidencia de inject4 |
| Antes de abrir GD con inject5 | inject5 `a9ce47f2…` (instalado) | **todavía inject4** `8f4a1acf…` |
| GD arranca | el usuario ve los 7 triggers de inject5 (T1–T7 coinciden con inject5; inject4 no tenía triggers) | — |
| Tras jugar y cerrar | `b2c7da2b…` 13:33:01 | `a84b0626…` 13:30:57 |

Comparación de las dos escrituras de inject5: mismos niveles, mismos objetos, mismos datos del
editor, mismo XML fuera de los niveles; **solo difiere `k18` del nivel de prueba (2 frente a 4)**.
`CCGameManager2.dat` también se escribió a las 13:30:57 y `CCGameManager.dat` a las 13:33:01.

## Conclusiones

1. **Con un principal válido, GD 2.1 arrancó con el principal** e ignoró un secundario con otros
   datos (inject4). Es **una observación**, no una regla documentada.
2. El secundario es un **estado anterior de la misma sesión**: GD lo escribe en un momento y el
   principal más tarde (aquí, al salir). Cuándo exactamente escribe cada uno no está verificado.
3. **No sabemos** si GD lee el secundario cuando el principal falta o no se puede leer (lo
   habitual en un archivo de respaldo, pero sin probar). Tampoco conviene probarlo.

## Riesgo si solo se restaura el principal

Tras restaurar BK5 sobre `CCLocalLevels.dat`, el secundario seguiría con inject6. Mientras el
principal sea válido, por lo observado GD usaría el principal. Pero si el principal llegara a
fallar (corte al escribir, archivo dañado…), un posible respaldo devolvería los datos de inject6.
Además deja dos archivos incoherentes, lo que complica cualquier comprobación posterior.

## Procedimiento seguro: dejar los dos coherentes

1. Antes de tocar nada, **guardar el secundario como evidencia** (archivo nuevo, `--update=none`)
   y comprobar que la copia es idéntica al secundario.
2. Restaurar BK5 sobre el **principal** y comprobar `fee1fa9d…`.
3. Restaurar BK5 sobre el **secundario** y comprobar `fee1fa9d…` (solo después del punto 1).
4. Comprobar que ambos son idénticos entre sí y a BK5, y verificar el manifiesto.

Así, lea GD el archivo que lea, obtiene el original. No se borra nada: el contenido de inject6 de
los dos archivos queda en `output/`. Los `CCGameManager*.dat` (estadísticas y ajustes del juego)
no contienen niveles y no se tocan; su copia original está en `backups_test`.

Para la instalación basta con el principal (por lo observado en inject5). Dejar el secundario con
inject5 durante la prueba también sirve de control: si GD mostrara datos de inject5, sabríamos
que lee el secundario.
