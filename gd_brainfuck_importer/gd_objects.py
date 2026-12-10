
"""Serialización de objetos usando el formato clave,valor de Geometry Dash."""

from __future__ import annotations

from typing import Iterable, Mapping


def format_gd_object(properties: Mapping[int, object]) -> str:
    """Convierte un objeto al formato de Geometry Dash."""
    parts: list[str] = []

    for key, value in properties.items():
        parts.append(str(key))
        parts.append(str(value))

    if not parts:
        raise ValueError("Un objeto GD no puede estar vacío")

    # Coma entre cada clave y su valor.
    return ",".join(parts)


def serialize_gd_objects(objects: Iterable[Mapping[int, object]]) -> str:
    """Concatena objetos separados por punto y coma."""
    encoded = [
        format_gd_object(properties)
        for properties in objects
    ]

    return ";".join(encoded) + (";" if encoded else "")
