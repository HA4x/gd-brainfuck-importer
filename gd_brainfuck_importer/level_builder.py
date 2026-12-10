
"""Construcción del contenido de un nivel de Geometry Dash."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .gd_objects import serialize_gd_objects


def build_level_objects(
    objects: Sequence[Mapping[int, object]],
) -> str:
    """Genera la cadena de objetos de un nivel."""
    return serialize_gd_objects(objects)


def build_level_from_triggers(
    triggers: Sequence[Mapping[str, Any]],
    columns: int = 10,
    spacing: int = 30,
) -> str:
    """Convierte triggers y genera su contenido serializado."""
    from .converter import convert_triggers

    objects = convert_triggers(
        triggers,
        columns=columns,
        spacing=spacing,
    )

    return build_level_objects(objects)


def append_level_objects(
    existing_level: str,
    new_objects: Sequence[Mapping[int, object]],
) -> str:
    """Añade objetos al final de los objetos existentes de un nivel.

    No modifica ni interpreta la sección de datos del editor.
    """
    new_data = build_level_objects(new_objects)

    if not new_data:
        return existing_level

    existing_level = existing_level.rstrip(";")

    if not existing_level:
        return new_data

    return existing_level + ";" + new_data
