"""Objetos de un nivel: lectura y escritura conservando el texto original.

Un objeto de GD es ``clave,valor,clave,valor,...``. Aquí se conserva el orden
y el texto exacto de cada valor: un objeto sin modificar se vuelve a escribir
idéntico. Solo las claves que se cambian explícitamente se reescriben.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from .gd_keys import KEY_GROUPS, KEY_OBJECT_ID, KEY_X, KEY_Y
from .level_codec import LevelContent


def split_object_pairs(raw: str) -> tuple[list[tuple[str, str]], str | None]:
    """Pares (clave, valor) y, si sobra un elemento, ese elemento."""
    parts = raw.split(",")
    leftover = parts[-1] if len(parts) % 2 else None
    pairs = list(zip(parts[0::2], parts[1::2]))
    return pairs, leftover


@dataclass
class LevelObject:
    pairs: list[tuple[str, str]]
    leftover: str | None = None
    index: int = 0
    _modified: bool = field(default=False, repr=False)
    _raw: str | None = field(default=None, repr=False)

    @classmethod
    def parse(cls, raw: str, index: int = 0) -> "LevelObject":
        pairs, leftover = split_object_pairs(raw)
        return cls(pairs=pairs, leftover=leftover, index=index, _raw=raw)

    @classmethod
    def from_mapping(cls, properties: Mapping[object, object]) -> "LevelObject":
        return cls(
            pairs=[(str(k), str(v)) for k, v in properties.items()],
            _modified=True,
        )

    # -- acceso -------------------------------------------------------------
    def get(self, key: str, default: str | None = None) -> str | None:
        for k, v in self.pairs:
            if k == key:
                return v
        return default

    def set(self, key: str, value: str) -> None:
        for i, (k, _) in enumerate(self.pairs):
            if k == key:
                self.pairs[i] = (k, value)
                self._modified = True
                return
        self.pairs.append((key, value))
        self._modified = True

    def keys(self) -> list[str]:
        return [k for k, _ in self.pairs]

    @property
    def object_id(self) -> str:
        return self.get(KEY_OBJECT_ID, "") or ""

    def _number(self, key: str) -> float | None:
        try:
            return float(self.get(key, ""))
        except (TypeError, ValueError):
            return None

    @property
    def x(self) -> float | None:
        return self._number(KEY_X)

    @property
    def y(self) -> float | None:
        return self._number(KEY_Y)

    @property
    def groups(self) -> list[int]:
        """Grupos según la clave 57 (hipótesis: ver gd_keys)."""
        return parse_group_list(self.get(KEY_GROUPS))

    # -- copia / serialización ----------------------------------------------
    def copy(self) -> "LevelObject":
        return LevelObject(
            pairs=list(self.pairs),
            leftover=self.leftover,
            index=self.index,
            _modified=self._modified,
            _raw=self._raw,
        )

    def serialize(self) -> str:
        if not self._modified and self._raw is not None:
            return self._raw
        text = ",".join(f"{k},{v}" for k, v in self.pairs)
        if self.leftover is not None:
            text += "," + self.leftover
        return text


def parse_group_list(value: str | None) -> list[int]:
    if not value:
        return []
    groups = []
    for part in value.split("."):
        part = part.strip()
        if part.lstrip("-").isdigit():
            groups.append(int(part))
    return groups


def format_group_list(groups: Iterable[int]) -> str:
    return ".".join(str(g) for g in groups)


def parse_objects(content: LevelContent) -> list[LevelObject]:
    return [
        LevelObject.parse(raw, index=i)
        for i, raw in enumerate(content.objects)
    ]


def serialize_objects(objects: Iterable[LevelObject]) -> list[str]:
    return [obj.serialize() for obj in objects]


def format_number(value: float) -> str:
    """Escribe un número sin decimales innecesarios (``165`` y no ``165.0``)."""
    if value == int(value):
        return str(int(value))
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def offset_objects(
    objects: Iterable[LevelObject],
    dx: float = 0.0,
    dy: float = 0.0,
) -> list[LevelObject]:
    """Copias desplazadas (claves 2 y 3, observadas). El resto no cambia."""
    result = []
    for obj in objects:
        moved = obj.copy()
        if dx and moved.x is not None:
            moved.set(KEY_X, format_number(moved.x + dx))
        if dy and moved.y is not None:
            moved.set(KEY_Y, format_number(moved.y + dy))
        result.append(moved)
    return result


def bounding_box(objects: Iterable[LevelObject]) -> tuple[float, float, float, float] | None:
    xs, ys = [], []
    for obj in objects:
        if obj.x is not None:
            xs.append(obj.x)
        if obj.y is not None:
            ys.append(obj.y)
    if not xs or not ys:
        return None
    return min(xs), min(ys), max(xs), max(ys)
