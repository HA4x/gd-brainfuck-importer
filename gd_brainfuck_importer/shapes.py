"""Generador de formas con objetos de Geometry Dash.

Solo usa lo verificado jugando en GD 2.2 (inject22b, reports/fase6-objetos-inject22-gd22.md):
- el pincho es el objeto 8 y, sin girar, apunta hacia arriba;
- la clave 6 es el giro en grados, positivo = sentido horario, admite decimales;
- el bloque es el objeto 1. Un bloque o un pincho miden 30 unidades.

Un pincho colocado en el ángulo θ (medido desde +x, en sentido antihorario)
apunta hacia fuera con ``6 = 90 − θ``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .level_objects import LevelObject

SPIKE = 8
BLOCK = 1
ROTATION_KEY = 6
UNIT = 30           # lado de un bloque y ancho de la base de un pincho
MAX_SPIKES = 360


def _num(value: float) -> str:
    value = round(value, 2)
    if value == 0:
        value = 0.0          # evita «-0»
    return str(int(value)) if value == int(value) else str(value)


def _object(object_id: int, x: float, y: float, rotation: float = 0.0) -> str:
    rotation = round(rotation % 360, 2) % 360
    text = f"1,{object_id},2,{_num(x)},3,{_num(y)}"
    return text + (f",{ROTATION_KEY},{_num(rotation)}" if rotation else "")


@dataclass(frozen=True)
class SpikeSphere:
    """Pinchos en círculo, todos hacia fuera, con un bloque opcional en el centro."""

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

    def object_strings(self) -> list[str]:
        items = [_object(SPIKE, x, y, rotation) for x, y, rotation in self.spikes()]
        if self.center_block:
            items.insert(0, _object(BLOCK, self.x, self.y))
        return items

    def objects(self) -> list[LevelObject]:
        return [LevelObject.parse(raw, i) for i, raw in enumerate(self.object_strings())]

    def bounds(self) -> tuple[float, float, float, float]:
        reach = self.radius + UNIT / 2
        return self.x - reach, self.y - reach, self.x + reach, self.y + reach


def free_spot(level_objects: list[LevelObject], radius: float, margin: float = 60.0,
              floor_y: float = 105.0) -> tuple[float, float]:
    """Centro para una forma de ``radius`` que quede a la derecha de todo lo que hay en el nivel."""
    reach = radius + UNIT / 2
    xs = []
    for obj in level_objects:
        try:
            xs.append(float(obj.x))
        except (TypeError, ValueError):
            continue
    start = (max(xs) + UNIT / 2 + margin) if xs else 0.0
    x = max(start + reach, reach + UNIT)
    y = max(floor_y + reach, reach + UNIT)
    snap = lambda v: math.floor(v / UNIT) * UNIT + UNIT / 2  # noqa: E731 - centro de celda
    return snap(x + UNIT - 1e-9), snap(y + UNIT - 1e-9)
