"""Análisis de niveles de referencia de Geometry Dash (Fase 1).

Compara los objetos de un nivel descodificado (por ejemplo, BF KEYS REF)
para averiguar qué clave guarda cada opción del editor.

Reglas:
- Solo lee: nunca modifica guardados ni archivos descodificados.
- Cada prueba se identifica por su marcador (un valor único escrito en el
  editor). El orden por X es solo una comprobación auxiliar.
- No cambia el conversor ni incorpora ninguna clave descubierta.

Uso:
    python -m gd_brainfuck_importer.ref_analysis --decoded TXT [--cases JSON]
                                                 [--output MD]
    python -m gd_brainfuck_importer.ref_analysis --save DAT [--level NOMBRE] ...
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from .level_codec import LevelContent, parse_level_text

DEFAULT_CASES = (
    Path(__file__).resolve().parent.parent / "reference" / "bf_keys_ref.json"
)
DEFAULT_OUTPUT_DIR = Path("output")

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


# --------------------------------------------------------------------------
# Hipótesis
# --------------------------------------------------------------------------

CONFIRMED = "confirmada"
REFUTED = "refutada"
NO_DATA = "sin datos"


@dataclass(frozen=True)
class HypothesisResult:
    case_id: str
    hypothesis: Hypothesis
    status: str
    evidence: str


def _keys_with_value(
    properties: Mapping[str, str],
    value: str,
    ignored_keys: Iterable[str],
) -> list[str]:
    ignored = set(ignored_keys)
    return sorted(
        (k for k, v in properties.items() if v == value and k not in ignored),
        key=key_sort,
    )


def _evaluate_absolute(
    hyp: Hypothesis,
    obj: GDObject,
    ignored_keys: Iterable[str],
) -> tuple[str, str]:
    """Prueba sin base: la clave debe tener el valor y nada más puede tenerlo."""
    observed = obj.properties.get(hyp.key)
    same_value = _keys_with_value(obj.properties, hyp.value, ignored_keys)

    if observed is None:
        if same_value:
            return REFUTED, (
                f"la clave {hyp.key} no aparece; el valor {hyp.value} está en "
                f"la clave {', '.join(same_value)}"
            )
        return NO_DATA, (
            f"no aparecen ni la clave {hyp.key} ni el valor {hyp.value}; "
            "¿se configuró la opción?"
        )
    if observed != hyp.value:
        return REFUTED, f"la clave {hyp.key} vale {observed}"
    if len(same_value) > 1:
        return NO_DATA, (
            f"el valor {hyp.value} aparece en varias claves "
            f"({', '.join(same_value)}); no se puede atribuir"
        )
    return CONFIRMED, (
        f"la clave {hyp.key} vale {observed} y ninguna otra clave tiene ese valor"
    )


def _describe_diff(diff: KeyDiff) -> str:
    parts = [f"+{k}={v}" for k, v in diff.added.items()]
    parts += [f"-{k}={v}" for k, v in diff.removed.items()]
    parts += [f"{k}: {old}→{new}" for k, (old, new) in diff.changed.items()]
    return ", ".join(parts)


def _evaluate_difference(
    hyp: Hypothesis,
    obj: GDObject,
    base_id: str,
    diff: KeyDiff,
) -> tuple[str, str]:
    """Prueba con base: la opción cambiada debe explicar la diferencia."""
    if diff.is_empty():
        return NO_DATA, (
            f"no hay diferencias con {base_id}; ¿se aplicó la opción en el editor?"
        )

    new_values = diff.new_values()
    if hyp.key in new_values:
        observed = new_values[hyp.key]
        if observed != hyp.value:
            return REFUTED, (
                f"la clave {hyp.key} cambia, pero vale {observed}"
            )
        rivals = [
            k for k, v in new_values.items() if v == hyp.value and k != hyp.key
        ]
        if rivals:
            return NO_DATA, (
                f"el valor {hyp.value} aparece también en {', '.join(rivals)}; "
                "no se puede atribuir"
            )
        return CONFIRMED, (
            f"respecto a {base_id}, la clave {hyp.key} pasa a valer {observed} "
            "y ninguna otra diferencia tiene ese valor"
        )

    if hyp.key in diff.removed:
        return REFUTED, f"la clave {hyp.key} desaparece respecto a {base_id}"

    if obj.properties.get(hyp.key) == hyp.value:
        return NO_DATA, (
            f"la clave {hyp.key} ya valía {hyp.value} en {base_id}; "
            "no se puede atribuir a la opción"
        )
    return REFUTED, (
        f"la clave {hyp.key} no cambia; las diferencias con {base_id} son: "
        f"{_describe_diff(diff)}"
    )


def evaluate_hypotheses(
    case: Identification,
    base: Identification | None,
    diff: KeyDiff | None,
    ignored_keys: Iterable[str],
) -> list[HypothesisResult]:
    """Solo confirma con evidencia suficiente; si no, queda como «sin datos»."""
    results: list[HypothesisResult] = []
    ignored = tuple(ignored_keys)

    for hyp in case.case.hypotheses:
        if case.obj is None:
            status, evidence = NO_DATA, f"prueba {case.status}"
        elif case.case.base is None:
            status, evidence = _evaluate_absolute(hyp, case.obj, ignored)
        elif base is None or base.obj is None or diff is None:
            status, evidence = NO_DATA, (
                f"la base {case.case.base} no está identificada"
            )
        else:
            status, evidence = _evaluate_difference(
                hyp, case.obj, base.case.id, diff
            )
        results.append(
            HypothesisResult(
                case_id=case.case.id,
                hypothesis=hyp,
                status=status,
                evidence=evidence,
            )
        )
    return results


# --------------------------------------------------------------------------
# Análisis completo
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Analysis:
    spec: ReferenceSpec
    source: str
    objects: tuple[GDObject, ...]
    identifications: tuple[Identification, ...]
    diffs: dict[str, KeyDiff | None]
    hypotheses: tuple[HypothesisResult, ...]
    unidentified: tuple[GDObject, ...]
    warnings: tuple[str, ...]


def analyze(spec: ReferenceSpec, content: LevelContent, source: str = "") -> Analysis:
    objects = parse_level_objects(content)
    identifications = identify_cases(spec, objects)
    by_id = {i.case.id: i for i in identifications}

    diffs: dict[str, KeyDiff | None] = {}
    results: list[HypothesisResult] = []
    for ident in identifications:
        base = by_id.get(ident.case.base) if ident.case.base else None
        diff = None
        if base is not None:
            diff = compare_with_base(ident, base, spec.ignored_keys)
            diffs[ident.case.id] = diff
        results.extend(evaluate_hypotheses(ident, base, diff, spec.ignored_keys))

    warnings: list[str] = []
    for ident in identifications:
        if ident.status == MISSING and not ident.case.optional:
            warnings.append(
                f"{ident.case.id}: no se encontró ningún objeto con el marcador "
                f"{ident.case.marker}"
            )
        elif ident.status == AMBIGUOUS:
            warnings.append(
                f"{ident.case.id}: el marcador {ident.case.marker} aparece en "
                f"{len(ident.candidates)} objetos; no se identifica"
            )
        elif ident.status == FOUND and len(ident.marker_keys) > 1:
            warnings.append(
                f"{ident.case.id}: el marcador {ident.case.marker} aparece en "
                f"varias claves ({', '.join(ident.marker_keys)})"
            )
    warnings.extend(check_x_order(identifications))
    for obj in objects:
        for message in obj.warnings:
            warnings.append(f"Objeto n.º {obj.index + 1}: {message}")

    return Analysis(
        spec=spec,
        source=source,
        objects=tuple(objects),
        identifications=tuple(identifications),
        diffs=diffs,
        hypotheses=tuple(results),
        unidentified=tuple(unidentified_objects(objects, identifications)),
        warnings=tuple(warnings),
    )


# --------------------------------------------------------------------------
# Informe Markdown
# --------------------------------------------------------------------------

def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _fmt_number(value: float | None) -> str:
    return "—" if value is None else f"{value:g}"


def _case_title(case: ReferenceCase) -> str:
    title = case.id
    if case.description:
        title += f" · {case.description}"
    return title


def format_markdown(analysis: Analysis) -> str:
    spec = analysis.spec
    found = [i for i in analysis.identifications if i.status == FOUND]
    lines: list[str] = [
        f"# Informe de referencia · {_md(spec.level)}",
        "",
        f"- Fuente: `{_md(analysis.source)}`" if analysis.source else "- Fuente: —",
        f"- Objetos en el nivel: {len(analysis.objects)}",
        f"- Pruebas identificadas: {len(found)} de {len(spec.cases)}",
        "",
        "> Este informe solo describe lo que Geometry Dash guardó. "
        "Ninguna clave se incorpora al conversor desde aquí.",
        "",
        "## 1. Observado en el nivel",
        "",
        "### Identificación (por marcador)",
        "",
        "| Prueba | Estado | Marcador | Clave del marcador | X | Y |",
        "|---|---|---|---|---|---|",
    ]

    for ident in analysis.identifications:
        status = ident.status
        if status == MISSING and ident.case.optional:
            status += " (opcional)"
        obj = ident.obj
        lines.append(
            f"| {_md(ident.case.id)} | {status} | {_md(ident.case.marker)} | "
            f"{', '.join(ident.marker_keys) or '—'} | "
            f"{_fmt_number(obj.x if obj else None)} | "
            f"{_fmt_number(obj.y if obj else None)} |"
        )

    if spec.ignored_keys:
        ignored = ", ".join(
            f"`{k}` ({_md(v)})" for k, v in sorted(spec.ignored_keys.items(),
                                                    key=lambda kv: key_sort(kv[0]))
        )
        lines += ["", f"Claves ignoradas en las comparaciones: {ignored} "
                      "y las claves de los marcadores."]

    for ident in found:
        if ident.case.base is not None:
            continue
        lines += [
            "",
            f"### {_md(_case_title(ident.case))} — propiedades completas",
            "",
        ]
        if ident.case.changed_in_editor:
            lines += [f"En el editor: {_md(ident.case.changed_in_editor)}", ""]
        lines += ["| Clave | Valor |", "|---|---|"]
        for key in sorted(ident.obj.properties, key=key_sort):
            lines.append(f"| {_md(key)} | {_md(ident.obj.properties[key])} |")

    lines += ["", "### Diferencias respecto a la base"]
    any_diff_case = False
    for ident in analysis.identifications:
        base_id = ident.case.base
        if base_id is None:
            continue
        any_diff_case = True
        lines += ["", f"#### {_md(_case_title(ident.case))} (frente a {base_id})", ""]
        if ident.case.changed_in_editor:
            lines += [f"En el editor: {_md(ident.case.changed_in_editor)}", ""]
        diff = analysis.diffs.get(ident.case.id)
        if diff is None:
            lines.append("Sin comparación: la prueba o su base no están identificadas.")
            continue
        if diff.is_empty():
            lines.append("Sin diferencias.")
            continue
        lines += [f"| Cambio | Clave | En {base_id} | En {ident.case.id} |",
                  "|---|---|---|---|"]
        for key, value in diff.added.items():
            lines.append(f"| aparece | {_md(key)} | — | {_md(value)} |")
        for key, value in diff.removed.items():
            lines.append(f"| desaparece | {_md(key)} | {_md(value)} | — |")
        for key, (old, new) in diff.changed.items():
            lines.append(f"| cambia | {_md(key)} | {_md(old)} | {_md(new)} |")
    if not any_diff_case:
        lines += ["", "No hay pruebas con base."]

    counts = {s: 0 for s in (CONFIRMED, REFUTED, NO_DATA)}
    for result in analysis.hypotheses:
        counts[result.status] += 1

    lines += [
        "",
        "## 2. Hipótesis",
        "",
        "Confirmada solo significa que coincide con lo guardado por GD con "
        "evidencia suficiente. Si no es concluyente, queda «sin datos».",
        "",
        f"Resumen: {counts[CONFIRMED]} confirmadas · {counts[REFUTED]} refutadas · "
        f"{counts[NO_DATA]} sin datos.",
        "",
    ]
    if analysis.hypotheses:
        lines += ["| Prueba | Clave | Valor esperado | Significado | Estado | Evidencia |",
                  "|---|---|---|---|---|---|"]
        for r in analysis.hypotheses:
            h = r.hypothesis
            lines.append(
                f"| {_md(r.case_id)} | {_md(h.key)} | {_md(h.value)} | "
                f"{_md(h.meaning)} | **{r.status}** | {_md(r.evidence)} |"
            )
    else:
        lines.append("No hay hipótesis definidas.")

    lines += ["", "## 3. Avisos", ""]
    if analysis.warnings:
        lines += [f"- {_md(w)}" for w in analysis.warnings]
    else:
        lines.append("Ninguno.")

    lines += ["", "### Objetos sin identificar", ""]
    if analysis.unidentified:
        lines += ["| Objeto n.º | X | Y | Clave 1 | Propiedades |", "|---|---|---|---|---|"]
        for obj in sort_by_position(analysis.unidentified):
            props = ", ".join(
                f"{k}={obj.properties[k]}"
                for k in sorted(obj.properties, key=key_sort)
            )
            lines.append(
                f"| {obj.index + 1} | {_fmt_number(obj.x)} | {_fmt_number(obj.y)} | "
                f"{_md(obj.properties.get('1', '—'))} | {_md(props)} |"
            )
    else:
        lines.append("Ninguno.")

    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Entrada / salida (solo lectura de las entradas)
# --------------------------------------------------------------------------

def load_spec(path: str | Path) -> ReferenceSpec:
    with Path(path).open(encoding="utf-8") as handle:
        return parse_spec(json.load(handle))


def load_decoded(path: str | Path) -> LevelContent:
    """Lee un k4 ya descodificado (el .txt que genera inspect_save)."""
    return parse_level_text(Path(path).read_text(encoding="utf-8"))


def load_from_save(save_path: str | Path, level_name: str) -> LevelContent:
    """Lee el nivel directamente del guardado, sin modificarlo."""
    from .inspect_save import inspect_level

    return inspect_level(save_path, level_name).content


def default_output(spec: ReferenceSpec) -> Path:
    slug = "-".join(spec.level.lower().split()) or "referencia"
    return DEFAULT_OUTPUT_DIR / f"{slug}-report.md"


def check_output_path(output: Path, inputs: Iterable[Path]) -> None:
    """El informe nunca puede sobrescribir una entrada ni otro tipo de archivo."""
    if output.suffix.lower() != ".md":
        raise ValueError(f"El informe debe ser un archivo .md: {output}")
    target = output.resolve()
    for path in inputs:
        if path.resolve() == target:
            raise ValueError(f"El informe no puede sobrescribir una entrada: {path}")


def write_report(text: str, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Compara los triggers de un nivel de referencia de GD y genera "
            "un informe Markdown (solo lectura)"
        )
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--decoded", type=Path,
                        help="k4 descodificado (.txt de inspect_save)")
    source.add_argument("--save", type=Path, help="CCLocalLevels.dat")
    parser.add_argument("--level", default=None,
                        help="nombre del nivel (por defecto, el de la definición)")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES,
                        help="definición de las pruebas (JSON)")
    parser.add_argument("--output", type=Path, default=None,
                        help="informe .md (por defecto, en output/)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        spec = load_spec(args.cases)
        output = args.output if args.output is not None else default_output(spec)
        inputs = [args.cases] + [p for p in (args.decoded, args.save) if p]
        check_output_path(output, inputs)

        if args.decoded is not None:
            content = load_decoded(args.decoded)
            source = str(args.decoded)
        else:
            level = args.level or spec.level
            content = load_from_save(args.save, level)
            source = f"{args.save} · nivel {level}"
    except FileNotFoundError as exc:
        print(f"No se encontró el archivo: {exc.filename}")
        return 1
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}")
        return 1

    analysis = analyze(spec, content, source=source)
    write_report(format_markdown(analysis), output)

    found = sum(1 for i in analysis.identifications if i.status == FOUND)
    statuses = [r.status for r in analysis.hypotheses]
    print(f"Pruebas identificadas: {found} de {len(spec.cases)}")
    print(
        f"Hipótesis: {statuses.count(CONFIRMED)} confirmadas, "
        f"{statuses.count(REFUTED)} refutadas, {statuses.count(NO_DATA)} sin datos"
    )
    print(f"Avisos: {len(analysis.warnings)}")
    print(f"Informe: {output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
