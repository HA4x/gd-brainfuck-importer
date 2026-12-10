# gd-brainfuck-importer

Herramienta de escritorio para importar en **Geometry Dash** (`CCLocalLevels.dat`):

- programas generados con **gd-brainfuck-web** ([ha4x.github.io/gd-brainfuck-triggers](https://ha4x.github.io/gd-brainfuck-triggers/));
- **niveles completos** de otro guardado;
- **objetos**, **triggers** y **grupos** de un nivel a otro, con sus dependencias.

> El guardado original **nunca** se modifica sin tu confirmación. Cada importación se guarda primero
> en un **archivo nuevo**, que se vuelve a leer y se valida antes de darlo por bueno.

## De un programa a un nivel jugable (verificado en GD 2.2)

1. En gd-brainfuck-web escribe el programa (pseudocódigo o Brainfuck directo), pulsa **Compilar**
   y descarga el JSON (`gd-brainfuck-triggers.json`).
2. Cierra Geometry Dash.
3. En la app (modo sencillo, el que se abre por defecto), tres pasos:
   1. **Tu guardado**: lo busca solo; si no, «Elegir…».
   2. **Tu programa**: «Abrir…» el JSON (o «Pegar»).
   3. **El nivel**: marca cuáles están vacíos y elige uno (créalo antes en GD si no tienes ninguno).

   Pulsa **Importar en Geometry Dash**. La app comprueba que GD está cerrado, guarda una copia
   validada, hace copia de seguridad de tu guardado y lo sustituye. **Deshacer** lo deja como estaba.
   El interruptor **Modo avanzado** muestra las pestañas de siempre (importar niveles, objetos y
   triggers, biblioteca, herramientas); la app recuerda el último modo usado.
   Por línea de comandos: `python -m gd_brainfuck_importer.dat_cli import-bf --target … --target-slot k_0 --json programa.json --output nuevo.dat`.
4. Abre GD y juega el nivel: el programa arranca cuando el jugador pasa por su Spawn de entrada
   (el objeto más a la izquierda). Los contadores que añade la app muestran el valor de cada variable.

Probado jugando: sumas, bucles, bucles anidados, desbordamiento de 8 bits e if/else desde
pseudocódigo (`reports/ESTADO.md`). Límites: `reports/ESTADO.md` → «Límites conocidos».

## Requisitos

- Python 3.10 o superior. No hace falta ningún paquete de PyPI (ver `requirements.txt`).
- Para la interfaz gráfica, `tkinter`. En Debian/Ubuntu/Linux Mint: `sudo apt install python3-tk`.

## Ejecutar

```bash
# Interfaz gráfica
python3 -m gd_brainfuck_importer.app

# Herramientas de línea de comandos para guardados
python3 -m gd_brainfuck_importer.dat_cli --help

# ANTIGUO: conversor clásico JSON → texto de objetos (no funciona en el juego)
python3 -m gd_brainfuck_importer examples/gd-brainfuck-triggers.json
```

Si se instala (`pip install .`), quedan disponibles los comandos `gd-brainfuck-importer-gui`,
`gd-brainfuck-dat` y `gd-brainfuck-importer`.

### Dónde está el guardado

- Windows: `%LOCALAPPDATA%\GeometryDash\CCLocalLevels.dat`
- Linux con Wine/Bottles/Proton: `<prefijo>/drive_c/users/<usuario>/AppData/Local/GeometryDash/`

Cierra Geometry Dash antes de copiarlo o sustituirlo: el juego reescribe el archivo al salir.

### Carpeta de la aplicación

Copias de seguridad, copias validadas y ajustes se guardan en `%LOCALAPPDATA%\GD Brainfuck Importer\`
(Windows) o `~/.local/share/gd-brainfuck-importer/` (Linux). Se puede cambiar con la variable de
entorno `GD_BF_IMPORTER_HOME`.

### Crear formas (los dos modos)

La página «Crear formas» añade formas hechas con bloques y pinchos a un nivel, con la misma
seguridad que la importación de programas: comprueba que Geometry Dash está cerrado, hace copia de
seguridad y se puede deshacer con un clic.

| Forma | Ajustes |
|---|---|
| Esfera de pinchos | pinchos, radio, centro (un bloque, círculo de bloques o nada), giro* |
| Círculo de bloques | radio en bloques, relleno o solo el borde |
| Plataforma | ancho, alto, pinchos encima/debajo, hueco* |
| Fila de pinchos | cantidad, hueco entre pinchos, hacia arriba/abajo, con bloques |
| Escalera | escalones, sube/baja, ancho y alto* del escalón, rellena o solo escalones |
| Pirámide | base, pincho en la cima, hueca* |
| Texto | el texto del cartel |

\* solo en el modo avanzado, que además permite elegir la posición exacta (x, y de la esquina
inferior izquierda; el suelo es y = 0). Si no, la forma se coloca sola 2 bloques detrás del último
objeto del nivel, apoyada en el suelo (las esferas y los textos, 3 bloques por encima). La vista
previa avisa si los pinchos se montan o si la forma queda bajo el suelo.

Solo usa piezas verificadas en GD 2.2: bloque (1), pincho (8), giro en la clave 6 (grados, sentido
horario; `reports/fase6-objetos-inject22-gd22.md`) y texto (914).

### Aviso de versiones nuevas

Al arrancar, la app consulta la última release publicada en GitHub (una petición a
`api.github.com`, sin datos del usuario). Si es más nueva que la instalada, la barra lateral
muestra «Versión X disponible» con un botón que abre la página de descarga. Sin conexión no
pasa nada. Se desactiva con el interruptor «Avisar de versiones nuevas».

## Flujo seguro (modo avanzado)

1. **Inicio → Abrir…** el `CCLocalLevels.dat` (mejor una copia).
2. Importa lo que quieras en las pestañas. Los cambios se hacen **en memoria**.
3. **Guardar cambios como…** crea un archivo **nuevo** y lo valida:
   formato nativo, slots `k_0…k_N` consecutivos, todos los niveles originales presentes e idénticos,
   número de objetos esperado. Si algo falla, no se escribe nada.
4. Prueba ese archivo en el juego (con copia de seguridad hecha).
5. Solo entonces, **Sustituir original…**: exige confirmación, comprueba que el original no ha cambiado
   desde que lo abriste (SHA-256) y crea antes una copia de seguridad en la carpeta de la aplicación.
6. **Restaurar copia…** devuelve cualquier copia de seguridad (guardando antes el archivo actual).

## Línea de comandos (`dat_cli`)

```bash
M="python3 -m gd_brainfuck_importer.dat_cli"
$M info CCLocalLevels.dat                       # formato, versión, niveles y objetos
$M level CCLocalLevels.dat --slot k_0           # metadatos y tipos de objetos
$M check archivo.dat                            # ¿se lee entero y es formato nativo?

$M import-levels  --target CCLocalLevels.dat --source otro.dat --slots k_0,k_3 \
                  --on-duplicate copia --output output/nuevo.dat
$M import-objects --target CCLocalLevels.dat --target-slot k_0 \
                  --source otro.dat --source-slot k_2 --select triggers \
                  --position after --output output/nuevo.dat      # --dry-run para ver el plan
$M import-bf      --target CCLocalLevels.dat --target-slot k_0 \
                  --json programa.json --position at --x 165 --y 15 --output output/nuevo.dat

$M backup CCLocalLevels.dat --dir backups
$M restore backups/CCLocalLevels.<fecha>.dat --to CCLocalLevels.dat
$M replace-original --copy output/nuevo.dat --original CCLocalLevels.dat \
                    --expected-sha <SHA-256 del original> --confirm
```

Selecciones de objetos: `all`, `triggers`, `group:N`, `id:N`, `indices:0,1,2`.
Los enlaces `108` que coincidan con el destino se renumeran (`--no-remap-links` para no hacerlo).
Posición: `keep` (igual que en el origen), `offset` (dx, dy), `at` (esquina en x, y), `after` (detrás del último objeto).

## Qué está verificado y qué no

Verificado con guardados reales de GD 2.1 (Linux + Bottles) y GD 2.2:

| Aspecto | Estado |
|---|---|
| Cifrado y compresión del guardado: XML → gzip → base64 urlsafe con `=` → XOR 11 | verificado |
| Cabecera `<?xml version="1.0"?>`; sin cambios, el XML se reescribe **idéntico byte a byte** | verificado |
| Estructura `LLM_01` → `k_0…k_N` (consecutivos), nivel nuevo en `k_0` | verificado |
| Nombres de nivel repetidos y niveles sin `k4` (se identifican por slot) | verificado |
| `k4`: base64 con `=` + gzip; `datos_editor;obj;obj;` (nivel vacío: `datos_editor;`) | verificado |
| Claves de objeto `1` (ID), `2` (X), `3` (Y) | verificado |
| Que GD 2.1 **cargue** un archivo escrito por esta herramienta | **verificado en el juego** (inject1, 2 y 3) |
| Importar objetos conservando claves, valores y orden; otros niveles intactos | **verificado en el juego** (inject3 + «Save and Exit», `reports/fase1-comparacion-inject3.md`) |
| `108`: GD lo renumera al guardar (identificador por nivel) | observado en el juego; significado exacto en hipótesis |
| `57` grupos (bloques y triggers) | **verificado en el editor** (inject5, inject6) |
| Significado de 6, 4/5, 32, 21/22, 41/43, 20/61, 24/25… | **hipótesis**: valores conservados (inject4), significado sin observar |
| `71` segundo grupo | **hipótesis** con evidencia estadística fuerte (`reports/fase4-triggers-analisis.md`) |
| Pulse (1006): 51 es grupo solo con `52=1` (si no, canal de color) | **hipótesis** con evidencia fuerte |
| GD conserva Toggle, Move, Spawn, Pickup y Count escritos por el importador | **verificado en el juego** (inject5) |
| Campos del editor de 51, 80, 77, 62, 28/29 (×3), 10, 30 en esos triggers | **verificado en el editor** (inject5) |
| Comportamiento de esos triggers al jugar | **pendiente**: prueba preparada (inject6) |
| `80` en objetos que no son Pickup/Count, nombres de triggers | **hipótesis** |
| Programa Brainfuck importado con la app o `dat_cli import-bf` (Pickup, Spawn, Instant Count, 87, Override, salida de bucle diferida) | **verificado en el juego** (GD 2.2, c = a + b, inject17) |
| Conversor clásico (`python -m gd_brainfuck_importer`) | **antiguo**: no funciona en el juego |
| Guardados de macOS (AES), archivos `.gmd` | no soportados |

Consecuencias:

- Los objetos se copian con su **texto exacto**: coordenadas, escala, rotación, grupos, canales y
  cualquier otra propiedad se conservan, aunque no se entiendan.
- Las dependencias (un trigger que apunta a un grupo) y los conflictos de grupos se **detectan** con las
  claves en hipótesis y se muestran como avisos. El **remapeo de grupos** es opcional y está marcado
  como no verificado.
- Los programas de gd-brainfuck se traducen con `bf_proposal` y lo verificado en GD 2.2
  (`reports/fase5-resultados-inject10-gd22.md`). El programa empieza al pasar el jugador por su
  Spawn de entrada. Los items (`80`) no se renumeran: importa en un nivel que no use los mismos
  items. El conversor clásico se conserva sin cambios y no funciona en el juego.
- Los canales de color de un nivel viven en sus datos de editor y **no** se copian al importar objetos
  en otro nivel.

## Herramientas de investigación (solo lectura o copias)

```bash
P="python3 -m gd_brainfuck_importer"
$P.import_check build --input COPIA.dat --target-level "NIVEL VACÍO" --source-level "OTRO" \
    --output output/x.dat --report output/x.md          # importa objetos reales, uno por propiedad
$P.import_check compare --expected output/x.dat --evidence output/after.dat \
    --target-level "NIVEL VACÍO" --report output/c.md    # compara con lo que guardó GD
$P.property_test build ...                              # significado de claves (inject4)
$P.trigger_test build ...                               # triggers con efectos visibles (inject5)
$P.key_survey GUARDADO.dat --report r.md                # inventario de claves
$P.trigger_survey GUARDADO.dat --report r.md            # referencias de triggers frente al azar
```

Los informes de cada fase están en `reports/`; el estado global, en `reports/ESTADO.md`.

## Pruebas

```bash
python3 -m unittest
GD_SAVE_PATH=/ruta/a/una/copia/CCLocalLevels.dat python3 -m unittest   # pruebas opcionales con un guardado real (solo lectura)
```

## Estructura

| Módulo | Función |
|---|---|
| `save_format` | detección, descifrado/cifrado y (des)compresión del `.dat` |
| `save_file` | modelo del guardado: niveles por slot, metadatos, serialización fiel |
| `level_codec` | contenido `k4` de un nivel |
| `level_objects` / `gd_keys` | objetos con su texto original; claves y su evidencia |
| `group_refs` | referencias por grupo, dependencias, conflictos, remapeo |
| `object_importer` | selección, plan e inserción de objetos/triggers |
| `level_merger` | importación de niveles completos y duplicados |
| `safe_io` | copias de seguridad, validación, escritura atómica, sustitución |
| `workspace` | sesión común a la GUI y la CLI |
| `app` / `dat_cli` | interfaz gráfica / línea de comandos |
| `converter`, `gd_objects`, `level_builder`, `json_loader`, `cli` | conversor gd-brainfuck (sin cambios) |
| `link_ids` | enlaces `108`: renumeración de los que chocan con el destino |
| `import_check`, `property_test`, `trigger_test` | generación y verificación de pruebas manuales en el juego |
| `key_survey`, `trigger_survey` | inventarios de claves y referencias en guardados reales |
| `bf_proposal` | propuesta (no conectada) de traducción Brainfuck → GD 2.1, validación del JSON y simuladores |
| `inspect_save`, `ref_analysis`, `level_injector`, `save_manager` | herramientas anteriores (compatibles) |
