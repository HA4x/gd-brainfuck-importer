"""Qué sabemos de las claves de los objetos de GD, con su nivel de evidencia.

Estados:
- OBSERVED: comprobado en guardados reales y coherente en todos los casos
  (por ejemplo, 2 y 3 son la posición X/Y de todos los objetos).
- HYPOTHESIS: formato observado en guardados reales, pero el significado
  todavía NO se ha verificado en el juego (Fase 1 pendiente).

Regla del proyecto: nada que sea HYPOTHESIS modifica objetos salvo que el
usuario lo active explícitamente (por ejemplo, el remapeo de grupos).
"""

from __future__ import annotations

from dataclasses import dataclass

OBSERVED = "observado"
HYPOTHESIS = "hipótesis"

KEY_OBJECT_ID = "1"
KEY_X = "2"
KEY_Y = "3"

# Pertenencia a grupos: lista de enteros separados por '.'.
# Formato observado en ~1 millón de objetos de guardados reales (2.1 y 2.2).
KEY_GROUPS = "57"


@dataclass(frozen=True)
class KeyInfo:
    key: str
    meaning: str
    status: str
    evidence: str


KEYS: dict[str, KeyInfo] = {
    info.key: info
    for info in (
        KeyInfo("1", "ID del tipo de objeto", OBSERVED,
                "presente en todos los objetos de los guardados reales"),
        KeyInfo("2", "posición X", OBSERVED,
                "presente en todos los objetos; coincide con la colocación"),
        KeyInfo("3", "posición Y", OBSERVED,
                "presente en todos los objetos; coincide con la colocación"),
        KeyInfo("57", "grupos del objeto (lista separada por '.')", HYPOTHESIS,
                "formato observado en guardados reales; significado no verificado"),
        KeyInfo("51", "grupo objetivo de un trigger", HYPOTHESIS,
                "aparece en triggers (901, 1006, 1049, 1268, 1611…)"),
        KeyInfo("71", "segundo grupo (centro / destino) de un trigger", HYPOTHESIS,
                "aparece en 901, 1346 y 1347"),
        KeyInfo("80", "item ID (o ID de bloque en objetos de colisión)", HYPOTHESIS,
                "aparece en 1611, 1811, 1815, 1816, 1817…; cambia de sentido según el objeto"),
        KeyInfo("21", "canal de color principal", HYPOTHESIS,
                "muy frecuente en decoración"),
        KeyInfo("22", "canal de color secundario", HYPOTHESIS,
                "muy frecuente en decoración"),
        KeyInfo("108", "identificador de enlace entre objetos (por nivel)", HYPOTHESIS,
                "GD 2.1 lo renumera de forma compacta al guardar conservando qué objetos "
                "lo comparten (inject3); en Future Funk 2 ocupa 1–5996 sin huecos"),
        KeyInfo("6", "rotación", HYPOTHESIS, "frecuente en decoración"),
        KeyInfo("32", "escala", HYPOTHESIS, "frecuente en decoración"),
    )
}

# Claves que (según la hipótesis) contienen UN grupo al que hace referencia
# un trigger. Excepción (hipótesis con evidencia, fase 4): en el Pulse (1006)
# la clave 51 es un grupo solo con 52 = 1; sin 52 es un canal de color.
GROUP_REFERENCE_KEYS: tuple[str, ...] = ("51", "71")

# Objetos en los que 51/71 se tratan como referencia a grupo. Fuera de esta
# lista, una clave 51/71 se considera de significado desconocido: no se
# remapea y se avisa.
GROUP_REFERENCE_OBJECTS: frozenset[str] = frozenset({
    "901",   # Move
    "1006",  # Pulse (solo con 52 = 1)
    "1007",  # Alpha
    "1049",  # Toggle
    "1268",  # Spawn
    "1346",  # Rotate
    "1347",  # Follow
    "1595",  # Touch
    "1611",  # Count
    "1616",  # Stop
    "1811",  # Instant Count
    "1812",  # On Death
    "1814",  # Follow Player Y
    "1815",  # Collision
    "1817",  # Pickup
})

# Nombres de triggers conocidos (hipótesis: lista de la comunidad). Solo se
# usan para etiquetar y filtrar; nunca para modificar objetos.
TRIGGER_NAMES: dict[str, str] = {
    "899": "Color",
    "901": "Move",
    "1006": "Pulse",
    "1007": "Alpha",
    "1049": "Toggle",
    "1268": "Spawn",
    "1346": "Rotate",
    "1347": "Follow",
    "1520": "Shake",
    "1585": "Animate",
    "1595": "Touch",
    "1611": "Count",
    "1616": "Stop",
    "1811": "Instant Count",
    "1812": "On Death",
    "1814": "Follow Player Y",
    "1815": "Collision",
    "1817": "Pickup",
    "1818": "BG Effect On",
    "1819": "BG Effect Off",
    "1912": "Random",
    "1913": "Camera Zoom",
    "1914": "Static Camera",
    "1916": "Camera Offset",
    "1917": "Reverse",
    "2015": "Camera Rotate",
    "2062": "Camera Edge",
    "2066": "Gravity",
    "2067": "Scale",
}


def is_trigger(object_id: str) -> bool:
    return object_id in TRIGGER_NAMES


def object_label(object_id: str) -> str:
    name = TRIGGER_NAMES.get(object_id)
    return f"{name} ({object_id})" if name else f"objeto {object_id}"
