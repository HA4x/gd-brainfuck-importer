"""Análisis de niveles de referencia de Geometry Dash (Fase 1).

Compara los objetos de un nivel descodificado (por ejemplo, BF KEYS REF)
para averiguar qué clave guarda cada opción del editor.

Reglas:
- Solo lee: nunca modifica guardados ni archivos descodificados.
- Cada prueba se identifica por su marcador (un valor único escrito en el
  editor). El orden por X es solo una comprobación auxiliar.
- No cambia el conversor ni incorpora ninguna clave descubierta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

from .level_codec import LevelContent

POSITION_X_KEY = "2"
POSITION_Y_KEY = "3"


# --------------------------------------------------------------------------
# Objetos
# --------------------------------------------------------------------------

@dataclass(frozen=True, eq=False)
class GDObject:
    """Objeto del nivel con sus propiedades tal como las guardó GD (texto)."""

    index: int
    raw: str
    properties: dict[str, str]
    warnings: tuple[str, ...] = ()

    def _number(self, key: str) -> float | None:
        value = self.properties.get(key)
        if value is None:
            return None
        try:
            return float(value)
        except ValueError:
            return None

    @property
    def x(self) -> float | None:
        return self._number(POSITION_X_KEY)

    @property
    def y(self) -> float | None:
        return self._number(POSITION_Y_KEY)


def parse_gd_object(raw: str, index: int = 0) -> GDObject:
    """Convierte ``1,1817,2,165,...`` en un diccionario clave → valor.

    Los valores se conservan como texto para ver el formato real.
    """
    parts = raw.split(",")
    warnings: list[str] = []

    if len(parts) % 2:
        warnings.append(
            f"número impar de elementos; se ignora el último ({parts[-1]!r})"
        )

    properties: dict[str, str] = {}
    for key, value in zip(parts[0::2], parts[1::2]):
        if key in properties:
            warnings.append(
                f"clave {key} repetida ({properties[key]!r} y {value!r}); "
                "se conserva la primera"
            )
            continue
        properties[key] = value

    return GDObject(
        index=index,
        raw=raw,
        properties=properties,
        warnings=tuple(warnings),
    )


def parse_level_objects(content: LevelContent) -> list[GDObject]:
    """Objetos del nivel en el orden en que aparecen en el texto."""
    objects: list[GDObject] = []
    for raw in content.objects:
        raw = raw.strip()
        if raw:
            objects.append(parse_gd_object(raw, index=len(objects)))
    return objects


def sort_by_position(objects: Iterable[GDObject]) -> list[GDObject]:
    """Ordena por X y luego por Y. Los objetos sin posición van al final."""

    def sort_key(obj: GDObject) -> tuple:
        x, y = obj.x, obj.y
        return (
            x is None,
            x if x is not None else 0.0,
            y if y is not None else 0.0,
            obj.index,
        )

    return sorted(objects, key=sort_key)


def key_sort(key: str) -> tuple:
    """Orden natural de claves: numéricas primero, de menor a mayor."""
    return (0, int(key), "") if key.isdigit() else (1, 0, key)


# --------------------------------------------------------------------------
# Definición de las pruebas
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Hypothesis:
    key: str
    value: str
    meaning: str


@dataclass(frozen=True)
class ReferenceCase:
    id: str
    marker: str
    description: str = ""
    block: str = ""
    changed_in_editor: str = ""
    base: str | None = None
    optional: bool = False
    hypotheses: tuple[Hypothesis, ...] = ()


@dataclass(frozen=True)
class ReferenceSpec:
    level: str
    cases: tuple[ReferenceCase, ...]
    ignored_keys: Mapping[str, str] = field(default_factory=dict)

    def case(self, case_id: str) -> ReferenceCase:
        for case in self.cases:
            if case.id == case_id:
                return case
        raise KeyError(case_id)


def _text(data: Mapping, name: str, where: str, default: str | None = None) -> str:
    value = data.get(name, default)
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError(f"{where}: '{name}' debe ser texto")
    return str(value)


def parse_spec(data: Mapping) -> ReferenceSpec:
    """Valida y convierte la definición JSON de las pruebas."""
    if not isinstance(data, Mapping):
        raise ValueError("La definición debe ser un objeto JSON")

    level = _text(data, "level", "definición")

    ignored = data.get("ignored_keys", {})
    if not isinstance(ignored, Mapping):
        raise ValueError("'ignored_keys' debe ser un objeto clave → motivo")
    ignored_keys = {str(k): str(v) for k, v in ignored.items()}

    raw_cases = data.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("'cases' debe ser una lista no vacía")

    cases: list[ReferenceCase] = []
    seen_ids: set[str] = set()
    seen_markers: dict[str, str] = {}

    for position, raw in enumerate(raw_cases, start=1):
        if not isinstance(raw, Mapping):
            raise ValueError(f"prueba {position}: debe ser un objeto")
        case_id = _text(raw, "id", f"prueba {position}")
        where = f"prueba {case_id}"

        if case_id in seen_ids:
            raise ValueError(f"{where}: id repetido")

        marker = _text(raw, "marker", where)
        if not marker:
            raise ValueError(f"{where}: el marcador no puede estar vacío")
        if marker in seen_markers:
            raise ValueError(
                f"{where}: el marcador {marker} ya lo usa {seen_markers[marker]}"
            )

        base = raw.get("base")
        if base is not None:
            base = str(base)
            if base not in seen_ids:
                raise ValueError(
                    f"{where}: la base {base} debe definirse antes que la prueba"
                )

        raw_hypotheses = raw.get("hypotheses", [])
        if not isinstance(raw_hypotheses, list):
            raise ValueError(f"{where}: 'hypotheses' debe ser una lista")
        hypotheses: list[Hypothesis] = []
        for h in raw_hypotheses:
            if not isinstance(h, Mapping):
                raise ValueError(f"{where}: cada hipótesis debe ser un objeto")
            hypotheses.append(
                Hypothesis(
                    key=_text(h, "key", where),
                    value=_text(h, "value", where),
                    meaning=_text(h, "meaning", where, ""),
                )
            )

        cases.append(
            ReferenceCase(
                id=case_id,
                marker=marker,
                description=_text(raw, "description", where, ""),
                block=_text(raw, "block", where, ""),
                changed_in_editor=_text(raw, "changed_in_editor", where, ""),
                base=base,
                optional=bool(raw.get("optional", False)),
                hypotheses=tuple(hypotheses),
            )
        )
        seen_ids.add(case_id)
        seen_markers[marker] = case_id

    return ReferenceSpec(
        level=level,
        cases=tuple(cases),
        ignored_keys=ignored_keys,
    )


# --------------------------------------------------------------------------
# Identificación
# --------------------------------------------------------------------------

FOUND = "identificada"
MISSING = "no encontrada"
AMBIGUOUS = "ambigua"


@dataclass(frozen=True)
class Identification:
    case: ReferenceCase
    status: str
    obj: GDObject | None = None
    marker_keys: tuple[str, ...] = ()
    candidates: tuple[GDObject, ...] = ()


def marker_keys_in(
    obj: GDObject,
    marker: str,
    ignored_keys: Iterable[str],
) -> tuple[str, ...]:
    """Claves (no ignoradas) cuyo valor es exactamente el marcador."""
    ignored = set(ignored_keys)
    return tuple(
        sorted(
            (k for k, v in obj.properties.items() if v == marker and k not in ignored),
            key=key_sort,
        )
    )


def identify_cases(
    spec: ReferenceSpec,
    objects: Sequence[GDObject],
) -> list[Identification]:
    """Identifica cada prueba por su marcador, nunca por su posición."""
    result: list[Identification] = []

    for case in spec.cases:
        matches = [
            (obj, keys)
            for obj in objects
            if (keys := marker_keys_in(obj, case.marker, spec.ignored_keys))
        ]

        if not matches:
            result.append(Identification(case=case, status=MISSING))
        elif len(matches) > 1:
            result.append(
                Identification(
                    case=case,
                    status=AMBIGUOUS,
                    candidates=tuple(obj for obj, _ in matches),
                )
            )
        else:
            obj, keys = matches[0]
            result.append(
                Identification(case=case, status=FOUND, obj=obj, marker_keys=keys)
            )

    return result


def unidentified_objects(
    objects: Sequence[GDObject],
    identifications: Sequence[Identification],
) -> list[GDObject]:
    claimed = {id(i.obj) for i in identifications if i.obj is not None}
    claimed.update(id(o) for i in identifications for o in i.candidates)
    return [obj for obj in objects if id(obj) not in claimed]


def check_x_order(identifications: Sequence[Identification]) -> list[str]:
    """Comprobación auxiliar: ¿están las pruebas en el orden previsto?

    El orden previsto es el de la definición. No cambia ninguna identificación.
    """
    warnings: list[str] = []
    found = [i for i in identifications if i.status == FOUND and i.obj is not None]

    without_x = [i.case.id for i in found if i.obj.x is None]
    if without_x:
        warnings.append(
            "Sin posición X válida: " + ", ".join(without_x)
        )

    placed = [i for i in found if i.obj.x is not None]
    expected = [i.case.id for i in placed]
    observed = [
        i.case.id
        for i in sorted(placed, key=lambda i: (i.obj.x, expected.index(i.case.id)))
    ]
    if observed != expected:
        warnings.append(
            "El orden por X no coincide con el previsto. "
            f"Previsto: {' → '.join(expected)}. "
            f"Observado: {' → '.join(observed)}."
        )

    by_x: dict[float, list[str]] = {}
    for i in placed:
        by_x.setdefault(i.obj.x, []).append(i.case.id)
    for x, ids in by_x.items():
        if len(ids) > 1:
            warnings.append(f"Misma X ({x:g}): {', '.join(ids)}")

    return warnings


# --------------------------------------------------------------------------
# Comparación
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class KeyDiff:
    added: dict[str, str]
    removed: dict[str, str]
    changed: dict[str, tuple[str, str]]
    ignored: tuple[str, ...] = ()

    def is_empty(self) -> bool:
        return not (self.added or self.removed or self.changed)

    def new_values(self) -> dict[str, str]:
        """Clave → valor en el objeto comparado, para claves nuevas o cambiadas."""
        values = dict(self.added)
        values.update({k: new for k, (_, new) in self.changed.items()})
        return values


def diff_properties(
    base: Mapping[str, str],
    other: Mapping[str, str],
    ignored_keys: Iterable[str] = (),
) -> KeyDiff:
    """Claves que aparecen, desaparecen o cambian de ``base`` a ``other``."""
    ignored = set(ignored_keys)
    base_keys = set(base) - ignored
    other_keys = set(other) - ignored

    def ordered(keys: Iterable[str]) -> list[str]:
        return sorted(keys, key=key_sort)

    return KeyDiff(
        added={k: other[k] for k in ordered(other_keys - base_keys)},
        removed={k: base[k] for k in ordered(base_keys - other_keys)},
        changed={
            k: (base[k], other[k])
            for k in ordered(base_keys & other_keys)
            if base[k] != other[k]
        },
        ignored=tuple(ordered(ignored & (set(base) | set(other)))),
    )


def compare_with_base(
    case: Identification,
    base: Identification,
    ignored_keys: Iterable[str],
) -> KeyDiff | None:
    """Diferencias de una prueba con su base, sin posición ni marcadores.

    Devuelve None si alguna de las dos no está identificada.
    """
    if case.obj is None or base.obj is None:
        return None
    ignored = set(ignored_keys) | set(case.marker_keys) | set(base.marker_keys)
    return diff_properties(base.obj.properties, case.obj.properties, ignored)
