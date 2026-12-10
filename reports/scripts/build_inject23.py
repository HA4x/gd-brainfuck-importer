"""inject23: las formas de «Crear formas» (código real de la app) en INJECT7, para verlas en GD 2.2.

Uso: py reports/scripts/build_inject23.py <guardado base> <salida>
Todo va por encima de lo que hay en INJECT7 (triggers hasta y 315; piezas de inject22b en
x 255–1005, y 495–795): fila a partir de x 1200, con la base en y 480 y una etiqueta encima.
"""
import sys
sys.path.insert(0, ".")
from gd_brainfuck_importer.workspace import Workspace
from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.object_importer import ImportOptions, POSITION_KEEP
from gd_brainfuck_importer.shapes import SHAPES, Piece, TEXT

BASE_Y, GAP = 480, 90
ROW = [
    ("1", "sphere", {"count": 24, "radius": 150, "core": "Círculo de bloques"}),
    ("2", "disk", {"radius": 3}),
    ("3", "disk", {"radius": 3, "fill": "Solo el borde"}),
    ("4", "platform", {"width": 6, "height": 2, "spikes": "Encima"}),
    ("5", "platform", {"width": 4, "height": 3, "fill": "Solo el borde", "spikes": "Debajo"}),
    ("6", "spikes", {"count": 4, "gap": 1, "base": "Con bloques"}),
    ("7", "spikes", {"count": 3, "direction": "Hacia abajo", "base": "Con bloques"}),
    ("8", "stairs", {"steps": 4, "step_width": 2}),
    ("9", "stairs", {"steps": 4, "step_width": 1, "direction": "Baja", "fill": "Solo los escalones"}),
    ("10", "pyramid", {"base": 7, "top": "Pincho en la cima"}),
    ("11", "pyramid", {"base": 7, "fill": "Solo el borde"}),
    ("12", "text", {"text": "¡Hola!"}),
]

base, out = sys.argv[1], sys.argv[2]
pieces, x, layout = [], 1200, []
for label, key, values in ROW:
    g = SHAPES[key].generate(values, x, BASE_Y)
    left, bottom, right, top = g.bounds()
    pieces += g.pieces
    pieces.append(Piece(TEXT, (left + right) / 2, top + 45, text=label))
    layout.append(f"{label}: {SHAPES[key].title} {values} → x {left:g}–{right:g}, y {bottom:g}–{top:g}, "
                  f"{len(g.pieces)} objetos")
    x = int(right) + GAP
objects = [LevelObject.parse(p.serialize(), i) for i, p in enumerate(pieces)]

ws = Workspace.open(base)
assert ws.save.level("k_0").name == "INJECT7"
plan = ws.plan_objects(objects, [o.index for o in objects], "k_0",
                       ImportOptions(position_mode=POSITION_KEEP, include_dependencies=False))
print("objetos:", plan.count, "| avisos:", plan.warnings)
ws.apply_objects(plan, "k_0")
r = ws.save_copy(out)
print(r.path, r.sha256)
print("\n".join(layout))
