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

GD 2.2: todas estas hipótesis están ya verificadas JUGANDO, más el orden de
ejecución (el Instant Count activa su grupo en el acto). El conjunto completo es
Assumptions.verified_gd22_loops(), con el que el ejemplo c = a + b dio 3, 4, 7, 0
en el juego (inject17). Todavía no conectado a la app.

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
    # Verificado jugando en inject16/17 (GD 2.2): el Activate Group del Instant Count ejecuta
    # el grupo EN EL ACTO, antes del siguiente trigger del grupo (orden de X), y un Spawn con
    # retardo pendiente que se reactiva reinicia la espera (modelo que reproduce inject16).
    instant_activation: bool = False
    # Retardo de la «salida diferida» de los bucles (None = no se aplica): ver defer_loop_exits.
    defer_exits: float | None = None

    @classmethod
    def verified_gd22_loops(cls) -> "Assumptions":
        """Todo lo verificado JUGANDO en GD 2.2 hasta inject17: programa c = a + b correcto.

        verified_gd22 + 87 = Multi Trigger (inject13: los bucles con 87 se repiten) + activación
        en el acto del Instant Count (inject16/17) + salida de bucle primero y diferida 0.02 s
        (inject17: F y G = 3, 4, 7, 0).
        """
        return replace(cls.verified_gd22(), multi_trigger_key="87", instant_activation=True,
                       defer_exits=0.02)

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


COUNTER, TEXT = "1615", "914"
# Disposición que se leyó bien JUGANDO en inject16–19 (en inject20, a y 165 con 60 de separación,
# quedaban altos y se solapaban): contador a y 105, etiqueta 60 más arriba, 150 entre contadores.
COUNTER_Y, COUNTER_LABEL_Y, COUNTER_SPACING = 105, 165, 150
MAX_COUNTERS = 16
_HIDDEN_CELL = __import__("re").compile(r"^(tmp|ctl)\d+$")
_OUTPUT_NOTE = __import__("re").compile(r"Salida: Item Display del Item (\d+)")


def counter_cells(document: dict[str, Any]) -> list[tuple[int, str]]:
    """Celdas que merece la pena mostrar: (item, etiqueta).

    - Las variables con nombre del programa (en Brainfuck directo, c0, c1…); se omiten las
      celdas auxiliares del compilador de la web (tmp*, ctl*).
    - Las celdas que el JSON marca como salida («.»). OJO: la web no deja rastro de un «.» que
      sea la última instrucción (su grupo no tiene triggers y no se exporta), por eso se
      muestran también las variables.
    Como mucho MAX_COUNTERS, en orden de item.
    """
    names = {i["item"]: str(i.get("name") or f"c{i.get('cell', '')}") for i in document.get("items", [])
             if isinstance(i.get("item"), int)}
    chosen = {item for item, name in names.items() if not _HIDDEN_CELL.match(name)}
    for g in document.get("groups", []):
        m = _OUTPUT_NOTE.search(str(g.get("note") or ""))
        if m:
            chosen.add(int(m.group(1)))
    return [(item, names.get(item, f"item {item}")) for item in sorted(chosen)[:MAX_COUNTERS]]


def _label(x: str, y: str, text: str) -> str:
    import base64
    encoded = base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii")
    return _pairs(1, TEXT, 2, x, 3, y, 31, encoded)


def defer_loop_exits(document: dict[str, Any], delay: float = 0.02,
                     reorder_only: bool = False) -> dict[str, Any]:
    """Copia del JSON con cada salida de bucle evaluada primero y lanzada con retardo.

    Por qué (verificado en inject16/17): el Instant Count ejecuta su grupo en el acto. En una
    comprobación de bucle «> 0 → cuerpo» seguida de «= 0 → salir», el cuerpo pone la celda a 0
    y la salida, evaluada justo después, sale con el bucle aún vivo. Con la salida PRIMERO y
    pasando por un Spawn con retardo (grupo «trampolín» nuevo), las dos comprobaciones ven el
    mismo valor y la salida ocurre después. Solo con el orden no basta si el código de después
    del bucle cambia la celda (reorder_only, solo para pruebas).
    """
    import copy
    doc = copy.deepcopy(document)
    triggers = doc["triggers"]
    used = [g["id"] for g in doc.get("groups", [])] + [doc.get("entryGroup") or 0]
    for t in triggers:
        used += [t["group"], t.get("target") if t["type"] == "Spawn" else 0, t.get("spawn") or 0]
    next_group = max(v for v in used if isinstance(v, int)) + 1
    next_id = max((t["id"] for t in triggers if isinstance(t.get("id"), int)), default=0) + 1
    by_group: dict[Any, list[dict]] = {}
    for t in triggers:
        by_group.setdefault(t["group"], []).append(t)
    result: list[dict] = []
    extra: list[dict] = []
    for group in dict.fromkeys(t["group"] for t in triggers):
        ts = by_group[group]
        counts = [t for t in ts if t["type"] == "Count"]
        bodies = [t for t in counts if t["mode"] == "larger" and t["target"] == 0]
        exits = [t for t in counts if t["mode"] == "equals" and t["target"] == 0
                 and any(b["item"] == t["item"] for b in bodies) and t.get("spawn") is not None]
        if exits and not reorder_only:
            for e in exits:
                doc.setdefault("groups", []).append(
                    {"id": next_group, "note": f"Salida diferida: {e.get('note', '')}".strip()})
                extra.append({"type": "Spawn", "group": next_group, "target": e["spawn"], "delay": delay,
                              "note": "Salida diferida", "id": next_id})
                e["spawn"] = next_group
                next_group += 1
                next_id += 1
        result += exits + [t for t in ts if t not in exits]
    doc["triggers"] = result + extra
    return doc


def propose(document: dict[str, Any], assumptions: Assumptions = Assumptions(),
            start_x: float = 105.0, y: float = 315.0, step: float = 30.0,
            entry_x: float = 45.0, value_counters: bool = False) -> Proposal:
    """Objetos GD propuestos. Con bloqueos no devuelve objetos (nunca algo a medias).

    value_counters: añade un contador (1615, verificado jugando en inject16) con su etiqueta por
    cada celda que interesa ver (ver counter_cells), en una fila después de los triggers.
    """
    errors = validate_document(document, assumptions.max_group)
    if errors:
        return Proposal([], [Blocker(None, e) for e in errors])
    blockers: list[Blocker] = []
    notes: list[str] = []
    if assumptions.defer_exits is not None:
        before = len(document["triggers"])
        document = defer_loop_exits(document, assumptions.defer_exits)
        added = len(document["triggers"]) - before
        if added:
            notes.append(f"{added} salida(s) de bucle evaluadas primero y diferidas "
                         f"{format_number(assumptions.defer_exits)} s (inject17)")
        errors = validate_document(document, assumptions.max_group)
        if errors:
            return Proposal([], [Blocker(None, e) for e in errors], notes)
    triggers = document["triggers"]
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
    if value_counters:
        cells = counter_cells(document)
        if cells:
            last_x = start_x + (len(triggers) - 1) * step   # último trigger de la fila
            x0 = last_x + 150
            for i, (item, label) in enumerate(cells):
                x = format_number(x0 + COUNTER_SPACING * i)
                objects.append(_pairs(1, COUNTER, 2, x, 3, COUNTER_Y, 80, item))
                objects.append(_label(x, str(COUNTER_LABEL_Y), label))
            notes.append(f"{len(cells)} contador(es) a partir de x={format_number(x0)}: "
                         + ", ".join(f"{label} (item {item})" for item, label in cells))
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
    if assumptions.instant_activation:
        return _simulate_gd_instant(raw_objects, assumptions, limit)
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


def _simulate_gd_instant(raw_objects: Sequence[str], assumptions: Assumptions,
                         limit: int, max_time: float | None = None) -> SimResult:
    """Modelo verificado en inject16/17 (GD 2.2).

    - Los triggers de un grupo se ejecutan en orden de X.
    - El Activate Group de un Instant Count ejecuta el grupo EN EL ACTO (antes del siguiente
      trigger del grupo que lo contiene).
    - Un Spawn con retardo que se reactiva mientras espera reinicia la espera (la anterior
      se pierde).
    Reprodujo exactamente inject16 (a = 1, b = 4, tmp = 2, c sin parar) e inject17 (F, G, H).
    """
    import heapq
    objects = [LevelObject.parse(r, i) for i, r in enumerate(raw_objects)]
    modes = {v: k for k, v in (assumptions.instant_count_modes or {}).items()}
    multi = assumptions.multi_trigger_key
    by_group: dict[int, list[LevelObject]] = {}
    for obj in objects:
        if obj.get("62") == "1":
            for g in obj.groups:
                by_group.setdefault(g, []).append(obj)
    for members in by_group.values():
        members.sort(key=lambda o: (float(o.x), o.index))
    items: dict[int, int] = {}
    fired: set[int] = set()
    queue: list[tuple[float, int, int, int | None]] = []
    pending: dict[int, int] = {}
    seq = 0
    events = 0

    def push(time: float, group: int, source: int | None) -> None:
        nonlocal seq
        seq += 1
        if source is not None:
            pending[source] = seq
        heapq.heappush(queue, (round(time * 1e6) / 1e6, seq, group, source))

    def run(group: int, time: float, depth: int) -> None:
        nonlocal events
        events += 1
        if events > limit or depth > 1000:
            return
        for obj in by_group.get(group, []):
            if (obj.index in fired and not assumptions.repeats_without_multi
                    and not (multi and obj.get(multi) == "1")):
                continue
            fired.add(obj.index)
            item = int(obj.get("80") or 0)
            amount = float(obj.get("77") or 0)
            if obj.object_id == PICKUP:
                if assumptions.override_key and obj.get(assumptions.override_key) == "1":
                    items[item] = int(amount)
                else:
                    items[item] = items.get(item, 0) + int(amount)
            elif obj.object_id == SPAWN:
                push(time + float(obj.get("63") or 0), int(obj.get("51")), obj.index)
            elif obj.object_id == INSTANT_COUNT:
                mode = modes.get(obj.get(assumptions.mode_key), "equals")
                v = items.get(item, 0)
                ok = {"equals": v == amount, "larger": v > amount, "smaller": v < amount}[mode]
                if ok and obj.get("56") == "1" and assumptions.activate_spawns:
                    run(int(obj.get("51")), time, depth + 1)

    for obj in sorted((o for o in objects if o.get("62") != "1"), key=lambda o: float(o.x)):
        if obj.object_id == SPAWN:
            push(0, int(obj.get("51")), None)
    while queue and events < limit:
        time, token, group, source = heapq.heappop(queue)
        if max_time is not None and time > max_time:
            heapq.heappush(queue, (time, token, group, source))
            break
        if source is not None:
            if pending.get(source) != token:
                continue  # la espera se reinició: esta activación se perdió
            del pending[source]
        run(group, time, 0)
    return SimResult(items, events, not queue)


def simulate_gd_until(raw_objects: Sequence[str], assumptions: Assumptions, seconds: float,
                      limit: int = 2_000_000) -> SimResult:
    """Estado a los `seconds` segundos (para comparar con lo que se ve en el juego)."""
    if not assumptions.instant_activation:
        raise ValueError("simulate_gd_until solo existe para el modelo con activación en el acto")
    return _simulate_gd_instant(raw_objects, assumptions, limit, max_time=seconds)


def same_result(a: SimResult, b: SimResult, cells: Iterable[int]) -> bool:
    return a.finished == b.finished and all(a.items.get(c, 0) == b.items.get(c, 0) for c in cells)
