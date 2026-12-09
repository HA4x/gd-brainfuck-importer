
"""Conversión modular de triggers a objetos de Geometry Dash."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TRIGGER_OBJECT_IDS = {
    "Pickup": 1817,
    "Spawn": 1268,
    "Count": 1611,
}


def trigger_coordinates(
    index: int,
    columns: int = 10,
    spacing: int = 30
) -> tuple[int, int]:
    """Calcula una posición única para cada objeto."""
    if columns <= 0:
        raise ValueError("columns debe ser mayor que cero")

    if spacing <= 0:
        raise ValueError("spacing debe ser mayor que cero")

    row, column = divmod(index, columns)

    return column * spacing, row * spacing


def _base_properties(
    trigger: Mapping[str, Any],
    x: int,
    y: int
) -> dict[int, object]:
    """Genera las propiedades básicas del objeto."""
    trigger_type = trigger["type"]

    if trigger_type not in TRIGGER_OBJECT_IDS:
        raise ValueError(
            f"Tipo de trigger no soportado: {trigger_type}"
        )

    return {
        1: TRIGGER_OBJECT_IDS[trigger_type],
        2: x,
        3: y,
    }


def convert_pickup(
    trigger: Mapping[str, Any],
    x: int,
    y: int
) -> dict[int, object]:
    """Convierte un trigger Pickup."""
    properties = _base_properties(trigger, x, y)

    properties.update({
        80: trigger["item"],
        77: trigger["count"],
    })

    return properties


def convert_spawn(
    trigger: Mapping[str, Any],
    x: int,
    y: int
) -> dict[int, object]:
    """Convierte un trigger Spawn."""
    properties = _base_properties(trigger, x, y)

    properties.update({
        51: trigger["target"],
        63: trigger.get("delay", 0),
    })

    return properties


def convert_count(
    trigger: Mapping[str, Any],
    x: int,
    y: int
) -> dict[int, object]:
    """Convierte un trigger Count."""
    properties = _base_properties(trigger, x, y)

    modes = {
        "equals": 1,
        "larger": 2,
        "smaller": 3,
    }

    properties[51] = trigger["target"]
    properties[80] = trigger["item"]

    if "count" in trigger:
        properties[77] = trigger["count"]

    mode = trigger.get("mode")

    if mode is not None:
        if mode not in modes:
            raise ValueError(
                f"Modo Count no soportado: {mode}"
            )

        properties[57] = modes[mode]

    return properties


def convert_triggers(
    triggers: Sequence[Mapping[str, Any]],
    columns: int = 10,
    spacing: int = 30,
) -> list[dict[int, object]]:
    """Convierte todos los triggers a objetos."""
    converters = {
        "Pickup": convert_pickup,
        "Spawn": convert_spawn,
        "Count": convert_count,
    }

    objects: list[dict[int, object]] = []

    for index, trigger in enumerate(triggers):
        trigger_type = trigger.get("type")

        converter = converters.get(str(trigger_type))

        if converter is None:
            raise ValueError(
                f"Tipo de trigger no soportado: {trigger_type}"
            )

        x, y = trigger_coordinates(
            index,
            columns=columns,
            spacing=spacing
        )

        objects.append(converter(trigger, x, y))

    return objects


def serialize_objects(
    objects: Sequence[Mapping[int, object]]
) -> str:
    """Serializa objetos al formato de Geometry Dash."""
    serialized_items = []

    for obj in objects:
        pairs = [
            f"{key},{value}"
            for key, value in obj.items()
        ]

        serialized_items.append(",".join(pairs))

    if not serialized_items:
        return ""

    return ";".join(serialized_items) + ";"


def triggers_to_gd_string(
    triggers: Sequence[Mapping[str, Any]],
    columns: int = 10,
    spacing: int = 30,
) -> str:
    """Convierte y serializa triggers directamente."""
    objects = convert_triggers(
        triggers,
        columns=columns,
        spacing=spacing
    )

    return serialize_objects(objects)
