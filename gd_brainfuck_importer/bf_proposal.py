"""PROPUESTA de traducción del JSON de gd-brainfuck-web a objetos de GD 2.1.

NO está conectada a la importación: `converter.py` sigue sin cambios hasta
que las hipótesis marcadas aquí se verifiquen en el juego. Sirve para fijar
el contrato JSON de la web, detectar qué impide traducir un programa y
comprobar, en simulación, que la traducción conserva su resultado.

Evidencia de cada decisión: reports/fase5-propuesta-conversor.md.

Claves usadas sin suposiciones (vistas en el editor de GD 2.1, inject5/6):
  51 grupo objetivo · 57 grupo propio · 62 Spawn Triggered · 80 Item ID ·
  77 Count / Target Count · 63 sin valor = Delay 0 · 36 (presente en todo
  trigger que escribe GD).

Hipótesis que hay que aceptar expresamente (Assumptions):
  - 87 = Multi Trigger: sin ella, un trigger lanzado por Spawn solo actuaría
    una vez y los bucles no funcionarían.
  - Instant Count (1811): valores de la clave del modo (88) para
    equals / larger / smaller.
  - Que un Instant Count con Activate Group (56) EJECUTE los triggers
    «Spawn Triggered» del grupo objetivo (y no solo lo active).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Sequence

from .level_objects import LevelObject, format_number

MAX_GROUP_21 = 999          # grupo más alto observado en Future Funk 2 (2.1)
PICKUP, SPAWN, COUNT, INSTANT_COUNT = "1817", "1268", "1611", "1811"
MODES = ("equals", "larger", "smaller")


# --------------------------------------------------------------------------
# Validación del contrato JSON (gd-brainfuck-web, src/gd.js)
# --------------------------------------------------------------------------

_REQUIRED = {
    "Pickup": {"group": int, "item": int, "count": int},
    "Spawn": {"group": int, "target": int},
    "Count": {"group": int, "item": int, "target": int, "mode": str},
}


def validate_document(document: dict[str, Any], max_group: int = MAX_GROUP_21) -> list[str]:
    """Errores del JSON que impedirían traducirlo con sentido (lista vacía = válido)."""
    errors: list[str] = []
    triggers = document.get("triggers")
    if not isinstance(triggers, list):
        return ["falta la lista 'triggers'"]
    groups_with_triggers = set()
    for n, trigger in enumerate(triggers, 1):
        where = f"trigger #{n} (id {trigger.get('id')!r})" if isinstance(trigger, dict) else f"trigger #{n}"
        if not isinstance(trigger, dict):
            errors.append(f"{where}: no es un objeto")
            continue
        kind = trigger.get("type")
        if kind not in _REQUIRED:
            errors.append(f"{where}: tipo no soportado {kind!r}")
            continue
        for name, expected in _REQUIRED[kind].items():
            value = trigger.get(name)
            if not isinstance(value, expected) or isinstance(value, bool):
                errors.append(f"{where}: '{name}' debe ser {expected.__name__} (es {value!r})")
        group = trigger.get("group")
        if isinstance(group, int):
            groups_with_triggers.add(group)
        if kind == "Count":
            if trigger.get("mode") not in MODES:
                errors.append(f"{where}: 'mode' debe ser uno de {', '.join(MODES)}")
            if trigger.get("spawn") is not None and not isinstance(trigger.get("spawn"), int):
                errors.append(f"{where}: 'spawn' debe ser un entero o null")
        if kind == "Spawn":
            delay = trigger.get("delay", 0)
            if not isinstance(delay, (int, float)) or isinstance(delay, bool) or delay < 0:
                errors.append(f"{where}: 'delay' debe ser un número ≥ 0")
        if kind == "Pickup" and not isinstance(trigger.get("override", False), bool):
            errors.append(f"{where}: 'override' debe ser true/false")
        for name in ("group", "target", "spawn"):
            if name == "target" and kind != "Spawn":
                continue
            value = trigger.get(name)
            if isinstance(value, int) and not 1 <= value <= max_group:
                errors.append(f"{where}: grupo '{name}'={value} fuera de 1..{max_group}")
        item = trigger.get("item")
        if isinstance(item, int) and item < 1:
            errors.append(f"{where}: 'item' debe ser ≥ 1")
    entry = document.get("entryGroup")
    if not isinstance(entry, int):
        errors.append("falta 'entryGroup' (grupo con el que empieza el programa)")
    elif triggers and entry not in groups_with_triggers:
        errors.append(f"el grupo de entrada {entry} no tiene triggers")
    return errors


# --------------------------------------------------------------------------
# Traducción propuesta
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Assumptions:
    multi_trigger_key: str | None = None
    instant_count_modes: dict[str, str | None] | None = None   # modo → valor de 88 (None = sin clave)
    activate_spawns: bool = False
    mode_key: str = "88"
    repeats_without_multi: bool = False     # los triggers lanzados se repiten sin 87
    override_key: str | None = None         # casilla Override del Pickup
    max_group: int = MAX_GROUP_21

    @classmethod
    def verified_gd22(cls) -> "Assumptions":
        """Hechos verificados JUGANDO en GD 2.2 (reports/fase4-resultados-inject*-gd22.md).

        88: sin 88 = igual, 1 = mayor, 2 = menor (inject8); 56=1 del Instant Count ejecuta los
        triggers Spawn Triggered del grupo (inject8 J); 139 = Override fija el valor (inject9 P/R).
        NO incluye cómo se repite un bucle: inject9 se leyó como «se repite sin 87», pero inject10–12
        (bucles sin 87 que dan una sola vuelta) lo contradicen; se aclara en inject13.
        """
        return cls(multi_trigger_key=None,
                   instant_count_modes={"equals": None, "larger": "1", "smaller": "2"},
                   activate_spawns=True, repeats_without_multi=False, override_key="139",
                   max_group=9999)

    @classmethod
    def gd22_with_multi_trigger(cls) -> "Assumptions":
        """verified_gd22 + HIPÓTESIS «87 = Multi Trigger permite repetir» (en prueba en inject13)."""
        return replace(cls.verified_gd22(), multi_trigger_key="87")

    @classmethod
    def unverified_for_simulation(cls) -> "Assumptions":
        """Todas las hipótesis aceptadas. SOLO para simular; no son hechos."""
        return cls(multi_trigger_key="87",
                   instant_count_modes={"equals": None, "larger": "1", "smaller": "2"},
                   activate_spawns=True)


@dataclass(frozen=True)
class Blocker:
    trigger_id: Any
    reason: str


@dataclass
class Proposal:
    objects: list[str]
    blockers: list[Blocker]
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.blockers


def overrides_as_additions(document: dict[str, Any]) -> set[Any]:
    """Pickups con override que equivalen a una suma.

    Al empezar el nivel los items valen 0, así que «item = v» equivale a
    «item += v» si ocurre en el grupo de entrada, nadie vuelve a lanzar ese
    grupo y ningún trigger anterior del grupo ha tocado el item.
    """
    entry = document.get("entryGroup")
    triggers = document.get("triggers", [])
    relaunched = any(
        (t.get("type") == "Spawn" and t.get("target") == entry)
        or (t.get("type") == "Count" and t.get("spawn") == entry)
        for t in triggers)
    if relaunched:
        return set()
    safe, touched = set(), set()
    for t in triggers:
        if t.get("group") != entry:
            continue
        if t.get("type") == "Pickup":
            if t.get("override") and t.get("item") not in touched:
                safe.add(t.get("id"))
            touched.add(t.get("item"))
    return safe


def _pairs(*items: Any) -> str:
    return ",".join(str(i) for i in items)


def propose(document: dict[str, Any], assumptions: Assumptions = Assumptions(),
            start_x: float = 105.0, y: float = 315.0, step: float = 30.0,
            entry_x: float = 45.0) -> Proposal:
    """Objetos GD propuestos. Con bloqueos no devuelve objetos (nunca algo a medias)."""
    errors = validate_document(document, assumptions.max_group)
    if errors:
        return Proposal([], [Blocker(None, e) for e in errors])
    triggers = document["triggers"]
    blockers: list[Blocker] = []
    notes: list[str] = []
    safe_overrides = overrides_as_additions(document)
    has_counts = any(t["type"] == "Count" for t in triggers)
    relaunched_groups = has_counts or any(
        sum(1 for u in triggers if u["type"] == "Spawn" and u["target"] == t["target"]) > 1
        for t in triggers if t["type"] == "Spawn")
    if relaunched_groups and assumptions.multi_trigger_key is None and not assumptions.repeats_without_multi:
        blockers.append(Blocker(None, "hay grupos que se lanzan varias veces (bucles): hace falta "
                                      "Multi Trigger (87, sin verificar: BF KEYS REF caso E2)"))
    if has_counts:
        if assumptions.instant_count_modes is None:
            blockers.append(Blocker(None, "los Count de la web comparan (equals/larger/smaller): en 2.1 "
                                          "el Count no tiene modo; el Instant Count (1811) sí, pero los "
                                          "valores de su clave de modo no están verificados (casos C1–C3)"))
        if not assumptions.activate_spawns:
            blockers.append(Blocker(None, "no está verificado que un Instant Count con Activate Group "
                                          "ejecute los triggers «Spawn Triggered» del grupo objetivo"))

    objects = [_pairs(1, SPAWN, 2, format_number(entry_x), 3, 15, 36, 1, 51, document["entryGroup"])]
    notes.append(f"Spawn de entrada en x={format_number(entry_x)} (se activa al pasar el jugador) → "
                 f"grupo {document['entryGroup']}")
    common_tail = [62, 1] + ([int(assumptions.multi_trigger_key), 1] if assumptions.multi_trigger_key else [])
    # Una sola fila con X creciente en el orden del programa: si GD ordena por
    # secciones de 100 de X al guardar, el orden relativo no cambia.
    for index, t in enumerate(triggers):
        x = format_number(start_x + index * step)
        head = [1, None, 2, x, 3, format_number(y), 57, t["group"], *common_tail, 36, 1]
        if t["type"] == "Pickup":
            use_override = bool(t.get("override")) and assumptions.override_key is not None
            if t.get("override") and not use_override and t["id"] not in safe_overrides:
                blockers.append(Blocker(t["id"], "Pickup con override: el Pickup de 2.1 no tiene esa "
                                                 "opción (captura de inject5) y no es una asignación inicial"))
                continue
            if t.get("override") and not use_override:
                notes.append(f"trigger {t['id']}: override inicial traducido como suma (items empiezan en 0)")
            head[1] = PICKUP
            body = [80, t["item"]] + ([77, t["count"]] if t["count"] else [])
            if use_override:
                body += [int(assumptions.override_key), 1]
        elif t["type"] == "Spawn":
            head[1] = SPAWN
            delay = t.get("delay", 0) or 0
            body = [51, t["target"]] + ([63, format_number(delay)] if delay else [])
        else:
            if t.get("spawn") is None:
                notes.append(f"trigger {t['id']}: Count sin grupo que lanzar (fin del programa); se omite")
                continue
            head[1] = INSTANT_COUNT
            body = [80, t["item"]] + ([77, t["target"]] if t["target"] else []) + [51, t["spawn"], 56, 1]
            mode_value = (assumptions.instant_count_modes or {}).get(t["mode"])
            if mode_value is not None:
                body += [int(assumptions.mode_key), mode_value]
        objects.append(_pairs(*head, *body))
    if blockers:
        return Proposal([], blockers, notes)
    return Proposal(objects, [], notes)


# --------------------------------------------------------------------------
# Simuladores (para comparar; no describen GD con certeza)
# --------------------------------------------------------------------------

class _Queue:
    def __init__(self):
        self.items: list[tuple[float, int, Any]] = []
        self.seq = 0

    def push(self, time: float, group: Any) -> None:
        self.items.append((round(time * 1e6) / 1e6, self.seq, group))
        self.seq += 1
        self.items.sort(key=lambda e: (e[0], e[1]))

    def pop(self):
        return self.items.pop(0)


@dataclass
class SimResult:
    items: dict[int, int]
    events: int
    finished: bool


def simulate_web(document: dict[str, Any], limit: int = 200_000) -> SimResult:
    """Port del simulador de gd-brainfuck-web (src/gd.js, simulate)."""
    by_group: dict[Any, list[dict]] = {}
    for t in document["triggers"]:
        by_group.setdefault(t["group"], []).append(t)
    items: dict[int, int] = {}
    queue, events = _Queue(), 0
    if document.get("entryGroup") is not None:
        queue.push(0, document["entryGroup"])
    while queue.items and events < limit:
        time, _, group = queue.pop()
        events += 1
        for t in by_group.get(group, []):
            if t["type"] == "Pickup":
                items[t["item"]] = t["count"] if t.get("override") else items.get(t["item"], 0) + t["count"]
            elif t["type"] == "Count":
                v = items.get(t["item"], 0)
                if {"equals": v == t["target"], "larger": v > t["target"], "smaller": v < t["target"]}[t["mode"]]:
                    queue.push(time, t.get("spawn"))
            elif t["type"] == "Spawn":
                queue.push(time + (t.get("delay") or 0), t["target"])
    return SimResult(dict(items), events, not queue.items)


def simulate_gd(raw_objects: Sequence[str], assumptions: Assumptions, limit: int = 200_000) -> SimResult:
    """Interpreta objetos GD con las HIPÓTESIS indicadas (no es el motor de GD)."""
    objects = [LevelObject.parse(r, i) for i, r in enumerate(raw_objects)]
    modes = {v: k for k, v in (assumptions.instant_count_modes or {}).items()}
    by_group: dict[int, list[LevelObject]] = {}
    for obj in objects:
        if obj.get("62") == "1":
            for g in obj.groups:
                by_group.setdefault(g, []).append(obj)
    fired: set[int] = set()
    items: dict[int, int] = {}
    queue, events = _Queue(), 0
    for obj in sorted((o for o in objects if o.get("62") != "1"), key=lambda o: float(o.x)):
        if obj.object_id == SPAWN:
            queue.push(0, int(obj.get("51")))
    multi = assumptions.multi_trigger_key
    while queue.items and events < limit:
        time, _, group = queue.pop()
        events += 1
        for obj in by_group.get(group, []):
            if (obj.index in fired and not assumptions.repeats_without_multi
                    and not (multi and obj.get(multi) == "1")):
                continue  # sin Multi Trigger: solo una vez (modelo de 2.1, hipótesis)
            fired.add(obj.index)
            item = int(obj.get("80") or 0)
            amount = float(obj.get("77") or 0)
            if obj.object_id == PICKUP:
                if assumptions.override_key and obj.get(assumptions.override_key) == "1":
                    items[item] = int(amount)
                else:
                    items[item] = items.get(item, 0) + int(amount)
            elif obj.object_id == SPAWN:
                queue.push(time + float(obj.get("63") or 0), int(obj.get("51")))
            elif obj.object_id == INSTANT_COUNT:
                mode = modes.get(obj.get(assumptions.mode_key), "equals")
                v = items.get(item, 0)
                ok = {"equals": v == amount, "larger": v > amount, "smaller": v < amount}[mode]
                if ok and obj.get("56") == "1" and assumptions.activate_spawns:
                    queue.push(time, int(obj.get("51")))
    return SimResult(items, events, not queue.items)


def same_result(a: SimResult, b: SimResult, cells: Iterable[int]) -> bool:
    return a.finished == b.finished and all(a.items.get(c, 0) == b.items.get(c, 0) for c in cells)
