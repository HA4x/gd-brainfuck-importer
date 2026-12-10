"""Qué sabemos de las claves de los objetos de GD, con su nivel de evidencia.

Estados:
- OBSERVED: comprobado en guardados reales y coherente en todos los casos
  (por ejemplo, 2 y 3 son la posición X/Y de todos los objetos).
- EDITOR: el valor aparece en un campo concreto del editor de GD 2.1
  (correspondencia clave → campo verificada; comportamiento al jugar, no).
- HYPOTHESIS: formato observado en guardados reales, pero el significado
  todavía NO se ha verificado en el juego.

Regla del proyecto: nada que sea HYPOTHESIS modifica objetos salvo que el
usuario lo active explícitamente (por ejemplo, el remapeo de grupos).
"""

from __future__ import annotations

from dataclasses import dataclass

OBSERVED = "observado"
HYPOTHESIS = "hipótesis"
# El editor de GD 2.1 muestra el valor de la clave en un campo concreto de
# Edit Object / Edit Group. Verifica la correspondencia clave → campo, NO
# el comportamiento al jugar.
EDITOR = "visto en el editor"
# Comportamiento comprobado jugando el nivel (con casos de control), no solo
# la correspondencia con un campo del editor.
PLAYED = "verificado jugando"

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
        KeyInfo("57", "grupos del objeto (lista separada por '.')", EDITOR,
                "Edit Group en GD 2.1: Toggle T7 «Group ID 3» (inject5); bloque A «Group ID 1» y su "
                "etiqueta de texto sin grupo (inject6); GD conserva 57 al reescribir (inject3–5)"),
        KeyInfo("51", "grupo objetivo de un trigger", PLAYED,
                "inject5 (GD 2.1): «Group ID» en Toggle y Spawn, «Target Group ID» en Move, «Target ID» en "
                "Count; GD 2.2 jugando: Toggle, Move, Spawn, Count e Instant Count actúan sobre ese grupo "
                "(inject7, inject8)"),
        KeyInfo("77", "cantidad (Pickup «Count») / valor objetivo (Count «Target Count»)", EDITOR,
                "inject5 (GD 2.1): Pickup «Count 3», Count «Target Count 3»; GD omite el valor 0"),
        KeyInfo("62", "Spawn Triggered", PLAYED,
                "inject5 (GD 2.1) y inject7 (GD 2.2): casilla marcada con 62=1; GD 2.2 jugando: un Toggle "
                "con 62=1 al final del nivel se ejecuta cuando lo lanza un Spawn (inject7 C) o un Instant "
                "Count con 56=1 (inject8)"),
        KeyInfo("56", "Activate Group (Toggle, Count, Instant Count)", PLAYED,
                "sin 56: casilla desmarcada (2.1 y 2.2) y el Toggle apaga el grupo (inject7 A); 56=1 en "
                "Instant Count: ejecuta los triggers Spawn Triggered del grupo objetivo (inject8 J, GD 2.2)"),
        KeyInfo("88", "modo de comparación del Instant Count (1811)", PLAYED,
                "GD 2.2 jugando (inject8, con controles): sin 88 = igual, 88=1 = mayor que, 88=2 = menor "
                "que; en el editor sin comprobar"),
        KeyInfo("139", "Override del Pickup (fija el item en vez de sumar)", PLAYED,
                "GD 2.2: casilla «Override» marcada (inject8 Q); jugando, item 5 → Pickup 139=1 Count 2 "
                "→ item 2, control de suma (7) negativo (inject9 P/R)"),
        KeyInfo("87", "Multi Trigger (permitir que un trigger lanzado se repita)", HYPOTHESIS,
                "GD 2.2: inject9 se leyó como «sin 87 se repite, con 87 no», pero inject10–12 (todo "
                "sin 87, incluida una réplica exacta del bucle de inject9) dan una sola vuelta; es "
                "probable que en inject9 se intercambiaran M y N al leerlos. Los bucles de los "
                "niveles del usuario llevan 62,1,87,1. Se aclara en inject13"),
        KeyInfo("449", "Pickup: sin casilla visible", OBSERVED,
                "GD 2.2 (inject8 Q): Pickup con 449=1 solo muestra «Spawn Trigger» marcado (por 62); "
                "aparece en Pickups creados por el usuario; significado sin identificar"),
        KeyInfo("155", "añadida por GD 2.2 a todos los objetos al guardar", OBSERVED,
                "inject7 e inject8: valores distintos según el objeto y el nivel; significado sin "
                "identificar; el importador no la escribe"),
        KeyInfo("28", "Move X (guardado = valor del editor × 3)", EDITOR,
                "inject5 (GD 2.1): 28=0 → «Move X 0»; 4142/4142 valores en 2.1 son múltiplos de 3"),
        KeyInfo("29", "Move Y (guardado = valor del editor × 3)", EDITOR,
                "inject5 (GD 2.1): 29=60 → «Move Y 20»; 4142/4142 valores en 2.1 son múltiplos de 3"),
        KeyInfo("10", "Move Time (segundos)", EDITOR, "inject5 (GD 2.1): 10=0.5 → «Move Time 0.50»"),
        KeyInfo("30", "Easing del Move", EDITOR, "inject5 (GD 2.1): 30=0 → «Easing None»"),
        KeyInfo("36", "presente en todos los triggers", OBSERVED,
                "7645/7645 triggers de Future Funk 2; GD la conserva; no se ve en el editor"),
        KeyInfo("71", "segundo grupo (centro / destino) de un trigger", HYPOTHESIS,
                "aparece en 901, 1346 y 1347"),
        KeyInfo("80", "item ID (o ID de bloque en objetos de colisión)", EDITOR,
                "inject5 (GD 2.1): «Item ID» en Pickup y Count; en otros objetos (1815, 1816…) sin verificar"),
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
