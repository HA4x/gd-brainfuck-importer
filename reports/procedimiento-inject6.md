# Procedimiento · prueba manual de inject6 (triggers, efectos visibles)

Preparado, **no ejecutado**. Cualquier paso que modifique el guardado activo requiere la
autorización expresa del usuario. Claude no abre el juego.

Estado de partida (2026-12-10, tras inject5):

| Archivo en la carpeta de GD | SHA-256 | Contenido |
|---|---|---|
| `CCLocalLevels.dat` | `b2c7da2b…` | guardado por GD tras inject5 (copiado a `output/CCLocalLevels_after_inject5.dat`) |
| `CCLocalLevels2.dat` | `a84b0626…` | segunda copia de GD tras inject5 (copiado a `output/CCLocalLevels2_after_inject5.dat`) |
| `CCLocalLevels_BACKUP_antes_inject5.dat` | `fee1fa9d…` | BK5 = original |

## 0. Variables y comprobaciones (solo lectura; GD cerrado)

```bash
G="$HOME/.var/app/com.usebottles.bottles/data/bottles/bottles/GeometryDash/drive_c/users/$USER/AppData/Local/GeometryDash"
P="$HOME/Escritorio/Escritorio/VSC/brainfuck-workspace/gd-brainfuck-importer"
pgrep -fa 'GeometryDash\.exe' || echo "GD cerrado"
sha256sum "$G/CCLocalLevels.dat"                 # b2c7da2b… (estado tras inject5)
sha256sum "$G/CCLocalLevels_BACKUP_antes_inject5.dat"   # fee1fa9d…
(cd "$P/output" && sha256sum -c CCLocalLevels_21_inject6.dat.sha256)
```

## 1. Instalar (modifica el guardado activo: requiere autorización)

```bash
cp "$P/output/CCLocalLevels_21_inject6.dat" "$G/CCLocalLevels.dat"
sha256sum "$G/CCLocalLevels.dat"                 # 30884ec2…356f
```

No hace falta una copia nueva: el estado actual ya está en `output/CCLocalLevels_after_inject5.dat`
y el original en BK5.

## 2. En el juego

1. **Editor** de «BF IMPORT TEST 21»: selecciona **solo el bloque A** (el cuadrado en x = 600,
   no la letra que está dos casillas más arriba) → **Edit Group** → anota los grupos. Repite con
   el bloque B. Cierra sin cambiar nada. **Save and Exit.**
2. **Play** (modo normal). Mira cada bloque al llegar a él; cada trigger está 150–200 unidades
   antes de su bloque, así que el bloque estará en pantalla cuando se active:

| Bloque | x | Qué anotar |
|---|---|---|
| A | 600 | ¿desaparece al acercarte (trigger en x = 450)? |
| B | 1050 | ¿se mueve? ¿hacia dónde, cuántos bloques del tamaño de B, de golpe o en ~0,5 s? |
| C | 1500 | ¿desaparece al acercarte (Spawn en x = 1350), al final del nivel o nunca? |
| D | 1950 | ¿desaparece al acercarte (Count x = 1780, Pickup x = 1800)? |
| E | 2400 | ¿se queda? |
| F | 2850 | ¿se queda? |

3. **Cierra GD por completo.**

## 3. Evidencia (solo crea archivos nuevos en el proyecto)

```bash
cp --update=none "$G/CCLocalLevels.dat"  "$P/output/CCLocalLevels_after_inject6.dat"
cp --update=none "$G/CCLocalLevels2.dat" "$P/output/CCLocalLevels2_after_inject6.dat"
cd "$P"
python3 -m gd_brainfuck_importer.import_check compare \
  --expected output/CCLocalLevels_21_inject6.dat --evidence output/CCLocalLevels_after_inject6.dat \
  --target-level "BF IMPORT TEST 21" --report output/CCLocalLevels_after_inject6.compare.md
```

## 4. Restaurar el original en LOS DOS archivos (requiere autorización)

Motivo: `reports/archivos-secundarios-gd.md`. Con GD cerrado:

```bash
M="$P/output/manifiesto_antes_inject6.sha256"
sha256sum -c "$M"                                  # todo «coincide»; si no, PARAR
# a) el secundario ya está guardado como evidencia (paso 3) y es idéntico:
cmp "$G/CCLocalLevels2.dat" "$P/output/CCLocalLevels2_after_inject6.dat" && echo "secundario guardado"
# b) principal
cp "$G/CCLocalLevels_BACKUP_antes_inject5.dat" "$G/CCLocalLevels.dat"
# c) secundario (solo si a) ha dicho «secundario guardado»)
cp "$G/CCLocalLevels_BACKUP_antes_inject5.dat" "$G/CCLocalLevels2.dat"
# d) comprobaciones
sha256sum "$G/CCLocalLevels.dat" "$G/CCLocalLevels2.dat"   # los dos fee1fa9d…
sha256sum -c "$M"
```

Los `CCGameManager*.dat` no se tocan (no contienen niveles).
