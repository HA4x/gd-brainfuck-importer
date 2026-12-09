"""Conversión modular de triggers a objetos de Geometry Dash."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TRIGGER_OBJECT_IDS = {
    "Pickup": 1817,
    "Spawn": 1268,
    "Count": 1611,
}


def trigger_coordinates(index: int, columns: int = 10, spacing: int = 30) -> tuple[int, int]:
    """Calcula una posición única: x = col * 30, y = row * 30."""
    if columns <= 0:
        raise ValueError("columns debe ser mayor que cero")
    if spacing <= 0:
        raise ValueError("spacing debe ser mayor que cero")
    row, column = divmod(index, columns)
    return column * spacing, row * spacing


def _base_properties(trigger: Mapping[str, Any], x: int, y: int) -> dict[int, object]:
    trigger_type = trigger["type"]
    if trigger_type not in TRIGGER_OBJECT_IDS:
        raise ValueError(f"Tipo de trigger no soportado: {trigger_type}")
    return {
        1: TRIGGER_OBJECT_IDS[trigger_type],
        2: x,
        3: y,
    }


def convert_pickup(trigger: Mapping[str, Any], x: int, y: int) -> dict[int, object]:
    properties = _base_properties(trigger, x, y)
    properties.update({
        51: trigger["item"],
        71: trigger["count"],
        72: 1 if trigger.get("override", False) else 0,
    })
    return properties


def convert_spawn(trigger: Mapping[str, Any], x: int, y: int) -> dict[int, object]:
    properties = _base_properties(trigger, x, y)
    properties.update({
        51: trigger["target"],
        62: trigger.get("delay", 0),
    })
    return properties


def convert_count(trigger: Mapping[str, Any], x: int, y: int) -> dict[int, object]:
    properties = _base_properties(trigger, x, y)
    modes = {"equals": 1, "larger": 2, "smaller": 3}
    mode = trigger.get("mode")
    if mode not in modes:
        raise ValueError(f"Modo Count no soportado: {mode}")
    properties.update({
        51: trigger["item"],
        56: trigger["target"],
        57: modes[mode],
        58: trigger.get("spawn", 0),
        71: 1 if trigger.get("multi", False) else 0,
    })
    return properties


def convert_triggers(
    triggers: Sequence[Mapping[str, Any]],
    columns: int = 10,
    spacing: int = 30,
) -> list[dict[int, object]]:
    """Convierte todos los triggers y asigna posiciones de cuadrícula únicas."""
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
            raise ValueError(f"Tipo de trigger no soportado: {trigger_type}")
        x, y = trigger_coordinates(index, columns=columns, spacing=spacing)
        objects.append(converter(trigger, x, y))

    return objects
