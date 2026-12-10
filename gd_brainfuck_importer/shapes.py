"""Generador de formas con objetos de Geometry Dash.

Solo usa piezas verificadas jugando en GD 2.2:
- bloque = objeto 1; pincho = objeto 8, que sin girar apunta hacia arriba
  (inject22b, reports/fase6-objetos-inject22-gd22.md);
- clave 6 = giro en grados, positivo = sentido horario, admite decimales (inject22b);
- texto = objeto 914 con el texto en base64 en la clave 31 (etiquetas de inject16–22).
Un bloque o un pincho miden 30 unidades; las celdas del editor tienen el centro en 15 + 30·k.

Cada forma se construye en coordenadas locales y ``Shape.generate`` la coloca con la esquina
inferior izquierda de su caja en (x, y), ajustada a la cuadrícula.
"""

from __future__ import annotations

import base64
import math
from dataclasses import dataclass, field
from typing import Any, Callable

from .level_objects import LevelObject

SPIKE = 8
BLOCK = 1
TEXT = 914
ROTATION_KEY = 6
UNIT = 30           # lado de un bloque y ancho de la base de un pincho
MAX_SPIKES = 360
MAX_OBJECTS = 10000
MANY_OBJECTS = 2000
TEXT_CHAR_WIDTH = 24   # aproximado (en inject22b «GIRO» medía unas 90 unidades)


def _num(value: float) -> str:
    value = round(value, 2)
    if value == 0:
        value = 0.0          # evita «-0»
    return str(int(value)) if value == int(value) else str(value)


@dataclass(frozen=True)
class Piece:
    object_id: int
    x: float
    y: float
    rotation: float = 0.0
    text: str | None = None

    def moved(self, dx: float, dy: float) -> "Piece":
        return Piece(self.object_id, self.x + dx, self.y + dy, self.rotation, self.text)

    def serialize(self) -> str:
        out = f"1,{self.object_id},2,{_num(self.x)},3,{_num(self.y)}"
        rotation = round(self.rotation % 360, 2) % 360
        if rotation:
            out += f",{ROTATION_KEY},{_num(rotation)}"
        if self.text is not None:
            out += ",31," + base64.urlsafe_b64encode(self.text.encode("utf-8")).decode("ascii")
        return out

    def half_size(self) -> tuple[float, float]:
        if self.object_id == TEXT and self.text is not None:
            return max(1, len(self.text)) * TEXT_CHAR_WIDTH / 2, UNIT / 2
        return UNIT / 2, UNIT / 2


def block(x: float, y: float) -> Piece:
    return Piece(BLOCK, x, y)


def spike(x: float, y: float, rotation: float = 0.0) -> Piece:
    return Piece(SPIKE, x, y, rotation)


def cell(i: int, j: int) -> tuple[float, float]:
    """Centro de la celda (i, j) contando desde la esquina inferior izquierda."""
    return UNIT * i + UNIT / 2, UNIT * j + UNIT / 2


# ----------------------------------------------------------------------
# Esfera de pinchos (la forma verificada en inject22b)
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class SpikeSphere:
    """Pinchos en círculo, todos hacia fuera, con un bloque opcional en el centro.

    Un pincho en el ángulo θ (desde +x, antihorario) apunta hacia fuera con ``6 = 90 − θ``.
    """

    x: float = 345.0
    y: float = 645.0
    radius: float = 75.0
    count: int = 16
    center_block: bool = True
    phase: float = 0.0      # giro de todo el anillo, en grados (antihorario)

    def validate(self) -> None:
        if not 1 <= self.count <= MAX_SPIKES:
            raise ValueError(f"El número de pinchos debe estar entre 1 y {MAX_SPIKES}")
        if self.radius <= 0:
            raise ValueError("El radio debe ser mayor que 0")
        for name, value in (("x", self.x), ("y", self.y), ("radio", self.radius), ("giro", self.phase)):
            if not math.isfinite(value):
                raise ValueError(f"{name} no es un número válido")

    def recommended_radius(self) -> float:
        """Radio mínimo para que los pinchos no se monten entre sí ni sobre el bloque."""
        # Bases de pinchos vecinos casi tocándose (cuerda ≥ 28): la esfera A de inject22b
        # (16 pinchos, radio 75) se veía limpia; la B (8 pinchos, radio 30) se montaba.
        apart = (UNIT - 2) / 2 / math.sin(math.pi / self.count) if self.count > 1 else 0.0
        clear = UNIT if self.center_block else UNIT / 2
        return math.ceil(max(apart, clear))

    def warnings(self) -> list[str]:
        problems = []
        if self.radius < self.recommended_radius():
            problems.append(f"Con {self.count} pinchos, a radio {_num(self.radius)} se montan unos sobre otros"
                            f" o sobre el bloque; se recomienda radio {_num(self.recommended_radius())} o más.")
        if self.y - self.radius - UNIT / 2 < 0:
            problems.append("Parte de la forma queda por debajo del suelo (y < 0).")
        if self.x - self.radius - UNIT / 2 < 0:
            problems.append("Parte de la forma queda antes del inicio del nivel (x < 0).")
        return problems

    def spikes(self) -> list[tuple[float, float, float]]:
        """(x, y, giro) de cada pincho."""
        self.validate()
        result = []
        for i in range(self.count):
            theta = self.phase + 360.0 * i / self.count
            a = math.radians(theta)
            result.append((self.x + self.radius * math.cos(a), self.y + self.radius * math.sin(a), 90.0 - theta))
        return result

    def pieces(self) -> list[Piece]:
        items = [spike(x, y, rotation) for x, y, rotation in self.spikes()]
        if self.center_block:
            items.insert(0, block(self.x, self.y))
        return items

    def object_strings(self) -> list[str]:
        return [p.serialize() for p in self.pieces()]

    def objects(self) -> list[LevelObject]:
        return [LevelObject.parse(raw, i) for i, raw in enumerate(self.object_strings())]

    def bounds(self) -> tuple[float, float, float, float]:
        reach = self.radius + UNIT / 2
        return self.x - reach, self.y - reach, self.x + reach, self.y + reach


# ----------------------------------------------------------------------
# Catálogo de formas con parámetros
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class Param:
    key: str
    label: str
    default: Any
    kind: str = "int"                 # int | float | choice | text
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] = ()
    advanced: bool = False            # solo se muestra en el modo avanzado

    def parse(self, raw: Any) -> Any:
        if self.kind == "choice":
            if raw not in self.choices:
                raise ValueError(f"{self.label}: elige una opción")
            return raw
        if self.kind == "text":
            text = str(raw).strip()
            if not text:
                raise ValueError(f"{self.label}: escribe algo")
            if self.maximum is not None and len(text) > self.maximum:
                raise ValueError(f"{self.label}: como mucho {int(self.maximum)} caracteres")
            return text
        try:
            value = float(str(raw).replace(",", ".").strip())
        except ValueError as exc:
            raise ValueError(f"{self.label}: debe ser un número") from exc
        if not math.isfinite(value):
            raise ValueError(f"{self.label}: debe ser un número")
        if self.kind == "int":
            if value != int(value):
                raise ValueError(f"{self.label}: debe ser un número entero")
            value = int(value)
        if self.minimum is not None and value < self.minimum or self.maximum is not None and value > self.maximum:
            raise ValueError(f"{self.label}: entre {_num(self.minimum)} y {_num(self.maximum)}")
        return value


@dataclass(frozen=True)
class Shape:
    key: str
    title: str
    subtitle: str
    params: tuple[Param, ...]
    build: Callable[[dict[str, Any]], list[Piece]]
    anchor: Callable[[dict[str, Any]], tuple[float, float] | None] = lambda v: cell(0, 0)
    ground: bool = True               # al colocarla sola: apoyada en el suelo o flotando
    check: Callable[[dict[str, Any]], list[str]] = lambda v: []

    def defaults(self) -> dict[str, Any]:
        return {p.key: p.default for p in self.params}

    def values(self, raw: dict[str, Any]) -> dict[str, Any]:
        return {p.key: p.parse(raw.get(p.key, p.default)) for p in self.params}

    def generate(self, raw: dict[str, Any], x: float = 0.0, y: float = 0.0) -> "Generated":
        """Coloca la forma con la esquina inferior izquierda de su caja en (x, y)."""
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError("La posición debe ser un número")
        values = self.values(raw)
        pieces = self.build(values)
        if not pieces:
            raise ValueError("La forma no tiene objetos")
        if len(pieces) > MAX_OBJECTS:
            raise ValueError(f"Son {len(pieces)} objetos; el máximo es {MAX_OBJECTS}")
        left, bottom, _right, _top = _bounds(pieces)
        dx, dy = x - left, y - bottom
        anchor = self.anchor(values)
        if anchor is not None:   # el ancla cae en el centro de una celda (redondeando hacia arriba)
            dx += (UNIT / 2 - (anchor[0] + dx)) % UNIT
            dy += (UNIT / 2 - (anchor[1] + dy)) % UNIT
        placed = [p.moved(dx, dy) for p in pieces]
        return Generated(self, values, placed, self.check(values))


@dataclass
class Generated:
    shape: Shape
    values: dict[str, Any]
    pieces: list[Piece]
    shape_warnings: list[str] = field(default_factory=list)

    def bounds(self) -> tuple[float, float, float, float]:
        return _bounds(self.pieces)

    def warnings(self) -> list[str]:
        problems = list(self.shape_warnings)
        left, bottom, _r, _t = self.bounds()
        if bottom < -0.01:
            problems.append("Parte de la forma queda por debajo del suelo (y < 0).")
        if left < -0.01:
            problems.append("Parte de la forma queda antes del inicio del nivel (x < 0).")
        if len(self.pieces) > MANY_OBJECTS:
            problems.append(f"Son muchos objetos ({len(self.pieces)}): el nivel puede ir lento en algunos equipos.")
        return problems

    def object_strings(self) -> list[str]:
        return [p.serialize() for p in self.pieces]

    def objects(self) -> list[LevelObject]:
        return [LevelObject.parse(raw, i) for i, raw in enumerate(self.object_strings())]

    def counts(self) -> dict[str, int]:
        names = {BLOCK: "bloques", SPIKE: "pinchos", TEXT: "textos"}
        out: dict[str, int] = {}
        for p in self.pieces:
            out[names[p.object_id]] = out.get(names[p.object_id], 0) + 1
        return out


def _bounds(pieces: list[Piece]) -> tuple[float, float, float, float]:
    left = bottom = math.inf
    right = top = -math.inf
    for p in pieces:
        hx, hy = p.half_size()
        left, bottom = min(left, p.x - hx), min(bottom, p.y - hy)
        right, top = max(right, p.x + hx), max(top, p.y + hy)
    return left, bottom, right, top


def _border(cells: set[tuple[int, int]]) -> set[tuple[int, int]]:
    return {(i, j) for i, j in cells
            if any((i + a, j + b) not in cells for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))}


# -- esfera ---------------------------------------------------------------------
CORE_BLOCK, CORE_DISK, CORE_NONE = "Un bloque", "Círculo de bloques", "Nada"


def _sphere(v: dict[str, Any]) -> list[Piece]:
    core = v["core"]
    sphere = SpikeSphere(0, 0, v["radius"], v["count"], center_block=core == CORE_BLOCK, phase=v["phase"])
    pieces = sphere.pieces()
    if core == CORE_DISK:
        # Bloques con la esquina más lejana dentro del anillo de bases de los pinchos.
        reach = (v["radius"] - UNIT / 2 - UNIT / 2 * math.sqrt(2)) / UNIT
        n = int(reach) + 1
        pieces = [block(UNIT * i, UNIT * j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                  if math.hypot(i, j) <= reach] + pieces
    return pieces


def _sphere_check(v: dict[str, Any]) -> list[str]:
    sphere = SpikeSphere(0, 0, v["radius"], v["count"], center_block=v["core"] != CORE_NONE)
    return [w for w in sphere.warnings() if "se montan" in w]


# -- círculo de bloques -----------------------------------------------------------
FILL, BORDER = "Relleno", "Solo el borde"


def _disk_cells(v: dict[str, Any]) -> set[tuple[int, int]]:
    r = v["radius"]
    cells = {(i, j) for i in range(-r, r + 1) for j in range(-r, r + 1) if math.hypot(i, j) <= r + 0.35}
    return cells if v["fill"] == FILL else _border(cells)


def _disk(v: dict[str, Any]) -> list[Piece]:
    return [block(UNIT * i, UNIT * j) for i, j in sorted(_disk_cells(v))]


# -- plataforma -------------------------------------------------------------------
NO_SPIKES, SPIKES_UP, SPIKES_DOWN, SPIKES_BOTH = "Sin pinchos", "Encima", "Debajo", "Encima y debajo"


def _platform(v: dict[str, Any]) -> list[Piece]:
    w, h = v["width"], v["height"]
    cells = {(i, j) for i in range(w) for j in range(h)}
    if v["fill"] == BORDER:
        cells = _border(cells)
    pieces = [block(*cell(i, j)) for i, j in sorted(cells)]
    if v["spikes"] in (SPIKES_UP, SPIKES_BOTH):
        pieces += [spike(*cell(i, h)) for i in range(w)]
    if v["spikes"] in (SPIKES_DOWN, SPIKES_BOTH):
        pieces += [spike(*cell(i, -1), 180) for i in range(w)]
    return pieces


# -- fila de pinchos -----------------------------------------------------------------
UP, DOWN = "Hacia arriba", "Hacia abajo"
WITH_BASE, NO_BASE = "Con bloques", "Sin bloques"


def _spike_row(v: dict[str, Any]) -> list[Piece]:
    step = 1 + v["gap"]
    columns = [k * step for k in range(v["count"])]
    pieces = []
    base = v["base"] == WITH_BASE
    if v["direction"] == UP:
        pieces += [spike(*cell(i, 1 if base else 0)) for i in columns]
        if base:
            pieces += [block(*cell(i, 0)) for i in range(columns[-1] + 1)]
    else:
        pieces += [spike(*cell(i, 0), 180) for i in columns]
        if base:
            pieces += [block(*cell(i, 1)) for i in range(columns[-1] + 1)]
    return pieces


# -- escalera ---------------------------------------------------------------------
GOING_UP, GOING_DOWN = "Sube", "Baja"
SOLID, STEPS_ONLY = "Rellena", "Solo los escalones"


def _stairs(v: dict[str, Any]) -> list[Piece]:
    n, sw, sh = v["steps"], v["step_width"], v["step_height"]
    pieces = []
    for s in range(n):
        level = (s + 1) if v["direction"] == GOING_UP else (n - s)
        top = level * sh - 1
        for i in range(s * sw, (s + 1) * sw):
            rows = range(top + 1) if v["fill"] == SOLID else [top]
            pieces += [block(*cell(i, j)) for j in rows]
    return pieces


# -- pirámide -------------------------------------------------------------------------
TOP_SPIKE, TOP_NONE = "Pincho en la cima", "Sin pincho"


def _pyramid(v: dict[str, Any]) -> list[Piece]:
    base = v["base"]
    cells = set()
    row = 0
    while base - 2 * row > 0:
        cells |= {(i, row) for i in range(row, base - row)}
        row += 1
    if v["fill"] == BORDER:
        cells = _border(cells)
    pieces = [block(*cell(i, j)) for i, j in sorted(cells, key=lambda c: (c[1], c[0]))]
    if v["top"] == TOP_SPIKE:
        last = row - 1
        tops = [i for i in range(last, base - last)]
        pieces += [spike(*cell(i, row)) for i in tops]
    return pieces


# -- texto ------------------------------------------------------------------------------
def _text(v: dict[str, Any]) -> list[Piece]:
    return [Piece(TEXT, 0, 0, text=v["text"])]


RADIUS_HELP = "Radio (30 = 1 bloque)"
SHAPES: dict[str, Shape] = {s.key: s for s in (
    Shape("sphere", "Esfera de pinchos", "Pinchos en círculo hacia fuera", (
        Param("count", "Pinchos", 16, minimum=3, maximum=120),
        Param("radius", RADIUS_HELP, 75, "float", minimum=30, maximum=900),
        Param("core", "Centro", CORE_BLOCK, "choice", choices=(CORE_BLOCK, CORE_DISK, CORE_NONE)),
        Param("phase", "Giro (°)", 0, "float", minimum=-360, maximum=360, advanced=True),
    ), _sphere, anchor=lambda v: (0.0, 0.0), ground=False, check=_sphere_check),
    Shape("disk", "Círculo de bloques", "Un círculo relleno o solo el borde", (
        Param("radius", "Radio (bloques)", 3, minimum=1, maximum=30),
        Param("fill", "Relleno", FILL, "choice", choices=(FILL, BORDER)),
    ), _disk, anchor=lambda v: (0.0, 0.0)),
    Shape("platform", "Plataforma", "Bloques en rectángulo, con pinchos si quieres", (
        Param("width", "Ancho (bloques)", 6, minimum=1, maximum=300),
        Param("height", "Alto (bloques)", 1, minimum=1, maximum=40),
        Param("spikes", "Pinchos", NO_SPIKES, "choice", choices=(NO_SPIKES, SPIKES_UP, SPIKES_DOWN, SPIKES_BOTH)),
        Param("fill", "Relleno", FILL, "choice", choices=(FILL, BORDER), advanced=True),
    ), _platform),
    Shape("spikes", "Fila de pinchos", "Pinchos seguidos o con huecos", (
        Param("count", "Pinchos", 3, minimum=1, maximum=300),
        Param("gap", "Hueco entre pinchos (bloques)", 0, minimum=0, maximum=20),
        Param("direction", "Dirección", UP, "choice", choices=(UP, DOWN)),
        Param("base", "Suelo", NO_BASE, "choice", choices=(NO_BASE, WITH_BASE)),
    ), _spike_row),
    Shape("stairs", "Escalera", "Escalones que suben o bajan", (
        Param("steps", "Escalones", 4, minimum=1, maximum=60),
        Param("direction", "Dirección", GOING_UP, "choice", choices=(GOING_UP, GOING_DOWN)),
        Param("step_width", "Ancho del escalón (bloques)", 2, minimum=1, maximum=20),
        Param("step_height", "Alto del escalón (bloques)", 1, minimum=1, maximum=10, advanced=True),
        Param("fill", "Relleno", SOLID, "choice", choices=(SOLID, STEPS_ONLY)),
    ), _stairs),
    Shape("pyramid", "Pirámide", "Bloques en pirámide escalonada", (
        Param("base", "Base (bloques)", 7, minimum=1, maximum=99),
        Param("top", "Cima", TOP_NONE, "choice", choices=(TOP_NONE, TOP_SPIKE)),
        Param("fill", "Relleno", FILL, "choice", choices=(FILL, BORDER), advanced=True),
    ), _pyramid),
    Shape("text", "Texto", "Un cartel con lo que escribas", (
        Param("text", "Texto", "¡Hola!", "text", maximum=80),
    ), _text, anchor=lambda v: None, ground=False),
)}


def free_spot(level_objects: list[LevelObject], shape: Shape, margin: float = 60.0) -> tuple[float, float]:
    """Esquina inferior izquierda para colocar una forma a la derecha de todo lo que hay en el nivel."""
    xs = []
    for obj in level_objects:
        try:
            xs.append(float(obj.x))
        except (TypeError, ValueError):
            continue
    x = math.ceil((max(xs) + UNIT / 2 + margin) / UNIT) * UNIT if xs else 0.0
    y = 0.0 if shape.ground else 3 * UNIT
    return max(x, 0.0), y
