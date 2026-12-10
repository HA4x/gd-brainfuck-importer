"""inject22b: las piezas de inject22 en INJECT7; k_51 vuelve a su estado anterior a inject22."""
import math, sys
sys.path.insert(0, ".")
from gd_brainfuck_importer.workspace import Workspace
from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.object_importer import ImportOptions, POSITION_KEEP
from gd_brainfuck_importer.bf_proposal import _label

SPIKE, BLOCK = 8, 1

def num(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else str(v)

def spike(x, y, rot):
    rot = rot % 360
    return f"1,{SPIKE},2,{num(x)},3,{num(y)}" + (f",6,{num(rot)}" if rot else "")

def ring(cx, cy, r, n):
    # Hipótesis: rotación positiva = horario; el pincho sin girar apunta hacia arriba.
    out = []
    for i in range(n):
        theta = 360 * i / n
        a = math.radians(theta)
        out.append(spike(cx + r * math.cos(a), cy + r * math.sin(a), 90 - theta))
    return out

objs = []
for i, rot in enumerate((0, 90, 180, 270)):          # referencia de giro
    x = 705 + 90 * i
    objs.append(spike(x, 525, rot))
    objs.append(_label(str(x), "585", str(rot)))
objs.append(_label("840", "630", "GIRO"))
objs += [f"1,{BLOCK},2,330,3,660"] + ring(330, 660, 75, 16) + [_label("330", "780", "A")]
objs += [f"1,{BLOCK},2,540,3,660"] + ring(540, 660, 30, 8) + [_label("540", "735", "B")]

objects = [LevelObject.parse(s, i) for i, s in enumerate(objs)]
ws = Workspace.open("output/gd22-despues-inject22/CCLocalLevels.dat")
before = Workspace.open("output/gd22-despues-app-sencillo/CCLocalLevels.dat")   # k_51 antes de inject22

k51 = ws.save.level("k_51")
assert k51.name == "Unnamed 0" and len(k51.content().objects) == 98
old = before.save.level("k_51")
assert len(old.content().objects) == 61
k51.set_text("k4", old.raw_k4)          # mismos objetos que antes; los datos de partida se conservan
ws._touch(k51)
ws._object_counts[id(k51.element)] = 61

assert ws.save.level("k_0").name == "INJECT7"
plan = ws.plan_objects(objects, [o.index for o in objects], "k_0",
                       ImportOptions(position_mode=POSITION_KEEP, include_dependencies=False))
print("objetos:", plan.count, "| avisos:", plan.warnings)
ws.apply_objects(plan, "k_0")
r = ws.save_copy("output/CCLocalLevels_22_inject22b.dat")
print(r.path, r.sha256)
