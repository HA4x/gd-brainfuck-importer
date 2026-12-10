"""Inventario de claves de objetos en guardados reales (solo lectura).

Describe el FORMATO observado de cada clave (frecuencia, tipo de valores,
rango, valores y objetos más frecuentes). No deduce significados: sirve para
elegir valores reales en pruebas y para detectar claves que se comportan
como identificadores (grupos, enlaces, canales, items…).

    python -m gd_brainfuck_importer.key_survey GUARDADO.dat [...] \
        [--level NOMBRE] [--objects 1817,1268] --report informe.md
"""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .gd_keys import KEYS, object_label
from .level_objects import LevelObject, parse_objects
from .save_file import SaveFile

_INT = re.compile(r"-?\d+$")
_FLOAT = re.compile(r"-?\d+\.\d+$")
_DOTTED = re.compile(r"\d+(\.\d+){2,}$|\d+\.\d+\.")
_HSV = re.compile(r"-?[\d.]+(a-?[\d.]+){4}$")


def value_kind(value: str) -> str:
    if value == "":
        return "vacío"
    if _INT.match(value):
        return "entero"
    if _HSV.match(value):
        return "cadena con 'a'"
    if _DOTTED.match(value):
        return "lista con '.'"
    if _FLOAT.match(value):
        return "decimal"
    return "texto"


@dataclass
class KeyStats:
    key: str
    count: int = 0
    kinds: Counter = field(default_factory=Counter)
    values: Counter = field(default_factory=Counter)
    object_ids: Counter = field(default_factory=Counter)
    minimum: float | None = None
    maximum: float | None = None

    def add(self, value: str, object_id: str) -> None:
        self.count += 1
        kind = value_kind(value)
        self.kinds[kind] += 1
        self.object_ids[object_id] += 1
        if len(self.values) < 5000 or value in self.values:
            self.values[value] += 1
        if kind in ("entero", "decimal"):
            number = float(value)
            self.minimum = number if self.minimum is None else min(self.minimum, number)
            self.maximum = number if self.maximum is None else max(self.maximum, number)

    @property
    def boolean_like(self) -> bool:
        return set(self.values) <= {"0", "1"}


@dataclass
class Survey:
    objects: int = 0
    levels: int = 0
    keys: dict[str, KeyStats] = field(default_factory=dict)
    per_object: dict[str, Counter] = field(default_factory=lambda: defaultdict(Counter))
    object_counts: Counter = field(default_factory=Counter)
    # Solo para los IDs de objeto que se quieren detallar.
    detail_ids: frozenset[str] = frozenset()
    detail_values: dict[tuple[str, str], Counter] = field(default_factory=lambda: defaultdict(Counter))

    def add_objects(self, objects: Iterable[LevelObject]) -> None:
        for obj in objects:
            self.objects += 1
            object_id = obj.object_id
            self.object_counts[object_id] += 1
            for key, value in obj.pairs:
                stats = self.keys.get(key)
                if stats is None:
                    stats = self.keys[key] = KeyStats(key)
                stats.add(value, object_id)
                self.per_object[object_id][key] += 1
                if object_id in self.detail_ids:
                    counter = self.detail_values[(object_id, key)]
                    if len(counter) < 200 or value in counter:
                        counter[value] += 1


def survey_saves(paths: Iterable[Path], level: str | None = None,
                 detail_ids: Iterable[str] = ()) -> Survey:
    survey = Survey(detail_ids=frozenset(detail_ids))
    for path in paths:
        save = SaveFile.load(path)
        for entry in save.levels():
            if level and entry.name != level:
                continue
            if not entry.has_data:
                continue
            try:
                objects = parse_objects(entry.content())
            except Exception:  # noqa: BLE001 — un nivel ilegible no detiene el inventario
                continue
            survey.levels += 1
            survey.add_objects(objects)
    return survey


def _known(key: str) -> str:
    info = KEYS.get(key)
    return f"{info.meaning} ({info.status})" if info else "—"


def _fmt(number: float | None) -> str:
    return "—" if number is None else f"{number:g}"


def format_survey(survey: Survey, title: str, sources: list[str], objects_detail: list[str]) -> str:
    lines = [
        f"# {title}", "",
        "Inventario de FORMATO, no de significado. Fuentes (solo lectura):", "",
        *[f"- `{s}`" for s in sources],
        "", f"Niveles: {survey.levels} · objetos: {survey.objects} · claves distintas: {len(survey.keys)}",
        "", "## Claves", "",
        "| Clave | Objetos | Tipos de valor | Rango | Valores más frecuentes | IDs de objeto más frecuentes | Estado conocido |",
        "|---|---|---|---|---|---|---|",
    ]
    ordered = sorted(survey.keys.values(), key=lambda s: (-s.count, int(s.key) if s.key.isdigit() else 10**9))
    for stats in ordered:
        kinds = ", ".join(f"{k} {n}" for k, n in stats.kinds.most_common(3))
        values = ", ".join(f"`{v}`×{n}" for v, n in stats.values.most_common(5))
        ids = ", ".join(f"{i}×{n}" for i, n in stats.object_ids.most_common(5))
        lines.append(
            f"| {stats.key} | {stats.count} | {kinds}{' (solo 0/1)' if stats.boolean_like else ''} | "
            f"{_fmt(stats.minimum)}…{_fmt(stats.maximum)} | {values} | {ids} | {_known(stats.key)} |"
        )
    for object_id in objects_detail:
        keys = survey.per_object.get(object_id)
        total = survey.object_counts.get(object_id, 0)
        lines += ["", f"## {object_label(object_id)} · {total} objetos", ""]
        if not keys:
            lines.append("No aparece en las fuentes.")
            continue
        lines += ["| Clave | Presente en | Valores más frecuentes en este objeto |", "|---|---|---|"]
        for key, count in sorted(keys.items(), key=lambda kv: (-kv[1], int(kv[0]) if kv[0].isdigit() else 0)):
            lines.append(f"| {key} | {count}/{total} | {_values_for(survey, key, object_id)} |")
    return "\n".join(lines) + "\n"


def _values_for(survey: Survey, key: str, object_id: str) -> str:
    counter = survey.detail_values.get((object_id, key))
    if not counter:
        return "—"
    shown = ", ".join(f"`{v}`×{n}" for v, n in counter.most_common(6))
    return shown + (f" … ({len(counter)} distintos)" if len(counter) > 6 else "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventario de claves de objetos (solo lectura)")
    parser.add_argument("saves", nargs="+", type=Path)
    parser.add_argument("--level", help="solo este nivel")
    parser.add_argument("--objects", default="", help="IDs de objeto a detallar, separados por comas")
    parser.add_argument("--title", default="Inventario de claves de objetos")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--label", action="append", default=[],
                        help="nombre a mostrar para cada guardado (en vez de su ruta)")
    args = parser.parse_args(argv)
    if args.report.suffix.lower() != ".md":
        print("Error: el informe debe ser .md")
        return 1
    if any(args.report.resolve() == s.resolve() for s in args.saves):
        print("Error: el informe no puede sobrescribir una entrada")
        return 1
    detail = [o.strip() for o in args.objects.split(",") if o.strip()]
    survey = survey_saves(args.saves, args.level, detail)
    labels = args.label or [str(s) for s in args.saves]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(format_survey(survey, args.title, labels, detail), encoding="utf-8")
    print(f"{survey.levels} niveles · {survey.objects} objetos · {len(survey.keys)} claves → {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
