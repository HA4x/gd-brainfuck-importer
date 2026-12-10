# Procedimiento · prueba manual de inject5 (triggers)

Lo ejecuta el usuario. Claude no copia nada al directorio de Geometry Dash ni ejecuta el juego.
Ver la auditoría en `fase4-auditoria-inject5.md` y los casos en
`output/CCLocalLevels_21_inject5.report.md`.

## 0. Variables (en una terminal; Geometry Dash CERRADO)

```bash
G="$HOME/.var/app/com.usebottles.bottles/data/bottles/bottles/GeometryDash/drive_c/users/$USER/AppData/Local/GeometryDash"
P="$HOME/Escritorio/Escritorio/VSC/brainfuck-workspace/gd-brainfuck-importer"
pgrep -fa GeometryDash || echo "GD cerrado"
```

## 1. Comprobar antes de tocar nada

```bash
sha256sum "$G/CCLocalLevels.dat"
# debe ser fee1fa9d445f5582d7180544f3af2ae32650e1497c5a78ff5ee06e767e357bcc; si no, PARAR
(cd "$P/output" && sha256sum -c CCLocalLevels_21_inject5.dat.sha256)
# debe decir «La suma coincide» (a9ce47f2…ebff4)
```

## 2. Copia de seguridad nueva (`-n` no sobrescribe nada que ya exista)

```bash
cp -n "$G/CCLocalLevels.dat" "$G/CCLocalLevels_BACKUP_antes_inject5.dat"
sha256sum "$G/CCLocalLevels_BACKUP_antes_inject5.dat"   # fee1fa9d…7bcc
```

## 3. Instalar la prueba

```bash
cp "$P/output/CCLocalLevels_21_inject5.dat" "$G/CCLocalLevels.dat"
sha256sum "$G/CCLocalLevels.dat"                          # a9ce47f2…ebff4
```

## 4. En el juego

1. **Editor** de «BF IMPORT TEST 21»: abre cada trigger con *Edit Object* y anota lo que muestra
   (Target Group ID, Item ID, Count, Move X/Y, Move Time, Spawn Triggered, Multi Trigger,
   Activate Group, Delay). Los triggers están en x = 280–300 y uno en x = 3000. **No cambies nada.**
2. **Save and Exit.**
3. **Juega el nivel** desde el principio (botón *Play* del nivel) y anota A–F en la columna
   «Observado» del informe de inject5: si cada bloque desaparece o se mueve, cuándo y hacia dónde.
4. **Cierra Geometry Dash por completo** (GD escribe el guardado al salir).

## 5. Guardar la evidencia y restaurar

```bash
cp -n "$G/CCLocalLevels.dat" "$P/output/CCLocalLevels_after_inject5.dat"
cp "$G/CCLocalLevels_BACKUP_antes_inject5.dat" "$G/CCLocalLevels.dat"
sha256sum "$G/CCLocalLevels.dat"                          # fee1fa9d…7bcc
```

## 6. Comparar (en el proyecto; solo lee)

```bash
cd "$P"
python3 -m gd_brainfuck_importer.import_check compare \
  --expected output/CCLocalLevels_21_inject5.dat \
  --evidence output/CCLocalLevels_after_inject5.dat \
  --target-level "BF IMPORT TEST 21" \
  --report output/CCLocalLevels_after_inject5.compare.md
```

Con eso y las anotaciones de los pasos 4.1 y 4.3 se actualizan `ESTADO.md` y `gd_keys`.
