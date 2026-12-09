
"""Conversión modular de triggers a objetos de Geometry Dash."""

TRIGGER_OBJECT_IDS = {
    "Pickup": 1817,
    "Spawn": 1268,
    "Count": 1611,
}


def trigger_coordinates(
    index: int,
    columns: int = 10,
    spacing: int = 30,
) -> tuple[int, int]:
    if columns <= 0:
        raise ValueError("columns debe ser mayor que cero")
    if spacing <= 0:
        raise ValueError("spacing debe ser mayor que cero")

    row, column = divmod(index, columns)
    return column * spacing, row * spacing


def _base_properties(trigger, x, y):
    trigger_type = trigger["type"]

    if trigger_type not in TRIGGER_OBJECT_IDS:
        raise ValueError(f"Tipo de trigger no soportado: {trigger_type}")

    return {
        1: TRIGGER_OBJECT_IDS[trigger_type],
        2: x,
        3: y,
    }


def convert_pickup(trigger, x, y):
    properties = _base_properties(trigger, x, y)

    properties.update({
        80: trigger["item"],
        77: trigger["count"],
    })

    return properties


def convert_spawn(trigger, x, y):
    properties = _base_properties(trigger, x, y)

    properties[51] = trigger["target"]

    delay = trigger.get("delay", 0)
    if delay:
        properties[63] = delay

    return properties


def convert_count(trigger, x, y):
    properties = _base_properties(trigger, x, y)

    properties[51] = trigger["target"]
    properties[80] = trigger["item"]

    if "count" in trigger:
        properties[77] = trigger["count"]

    # Multi Activate: propiedad 104.
    if trigger.get("multi", False):
        properties[104] = 1

    return properties


def convert_triggers(triggers, columns=10, spacing=30):
    converters = {
        "Pickup": convert_pickup,
        "Spawn": convert_spawn,
        "Count": convert_count,
    }

    objects = []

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
            spacing=spacing,
        )

        objects.append(converter(trigger, x, y))

    return objects


def serialize_objects(objects):
    serialized_items = []

    for obj in objects:
        pairs = [
            f"{key},{value}"
            for key, value in obj.items()
        ]
        serialized_items.append(",".join(pairs))

    return ";".join(serialized_items) + (
        ";" if serialized_items else ""
    )


def triggers_to_gd_string(triggers, columns=10, spacing=30):
    objects = convert_triggers(
        triggers,
        columns=columns,
        spacing=spacing,
    )

    return serialize_objects(objects)
