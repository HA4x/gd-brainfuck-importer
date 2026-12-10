"""Análisis de triggers y referencias en guardados reales (fase 4, solo lectura).

Pone a prueba con datos las hipótesis de gd_keys, sin darlas por buenas:

- 51/71 = grupo al que apunta un trigger. Si es cierto, casi todos los
  valores deberían ser grupos que existen (clave 57 de algún objeto) del
  mismo nivel. Como referencia se calcula qué fracción de números del mismo
  rango existe como grupo por azar.
- 80 = item ID compartido por Pickup / Count / Instant Count / Collision…
  Se comprueba si los valores de unos aparecen en los otros.

Una coincidencia alta es evidencia a favor, nunca una verificación: el
comportamiento solo se verifica en el juego.

    python -m gd_brainfuck_importer.trigger_survey GUARDADO.dat --report informe.md
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from .gd_keys import GROUP_REFERENCE_KEYS, is_trigger, object_label
from .group_refs import groups_defined
from .level_objects import LevelObject, parse_objects
from .save_file import SaveFile

ITEM_KEY = "80"


@dataclass
class RefStats:
    total: int = 0
    zero: int = 0
    existing: int = 0
    missing_values: Counter = field(default_factory=Counter)

    @property
    def nonzero(self) -> int:
        return self.total - self.zero

    @property
    def ratio(self) -> float | None:
        return self.existing / self.nonzero if self.nonzero else None


@dataclass
class LevelTriggers:
    name: str
    objects: int
    triggers: Counter
    groups: int
    max_group: int
    # (id de trigger, clave) → estadística
    refs: dict[tuple[str, str], RefStats]
    baseline: float | None
    items: dict[str, Counter]           # id de objeto → valores de 80
    keys_by_trigger: dict[str, Counter]  # id → claves usadas
    examples: dict[str, str]


def _int(value: str | None) -> int | None:
    if value is None:
        return None
    value = value.strip()
    return int(value) if value.lstrip("-").isdigit() else None


def analyse_level(name: str, objects: Sequence[LevelObject]) -> LevelTriggers:
    members = groups_defined(objects)
    existing = set(members)
    max_group = max(existing, default=0)
    refs: dict[tuple[str, str], RefStats] = defaultdict(RefStats)
    triggers: Counter = Counter()
    items: dict[str, Counter] = defaultdict(Counter)
    keys_by_trigger: dict[str, Counter] = defaultdict(Counter)
    examples: dict[str, str] = {}

    for obj in objects:
        object_id = obj.object_id
        if obj.get(ITEM_KEY) is not None:
            items[object_id][obj.get(ITEM_KEY)] += 1
        if not is_trigger(object_id):
            continue
        triggers[object_id] += 1
        examples.setdefault(object_id, obj.serialize())
        for key in obj.keys():
            keys_by_trigger[object_id][key] += 1
        for key in GROUP_REFERENCE_KEYS:
            value = _int(obj.get(key))
            if obj.get(key) is None:
                continue
            stats = refs[(object_id, key)]
            stats.total += 1
            if not value:
                stats.zero += 1
            elif value in existing:
                stats.existing += 1
            else:
                stats.missing_values[value] += 1

    # Probabilidad de acertar un grupo existente eligiendo al azar en 1..máx.
    references = [_int(o.get(k)) for o in objects if is_trigger(o.object_id) for k in GROUP_REFERENCE_KEYS]
    top = max([r for r in references if r] + [max_group], default=0)
    baseline = len([g for g in existing if 0 < g <= top]) / top if top else None
    return LevelTriggers(name, len(objects), triggers, len(existing), max_group, dict(refs),
                         baseline, dict(items), dict(keys_by_trigger), examples)


def analyse_saves(paths: Iterable[Path], level: str | None = None) -> list[LevelTriggers]:
    result = []
    for path in paths:
        save = SaveFile.load(path)
        for entry in save.levels():
            if level and entry.name != level:
                continue
            if not entry.has_data:
                continue
            objects = parse_objects(entry.content())
            if any(is_trigger(o.object_id) for o in objects):
                result.append(analyse_level(entry.name or entry.slot, objects))
    return result


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.1f} %"


def format_report(levels: Sequence[LevelTriggers], sources: Sequence[str], title: str,
                  per_level: bool = True) -> str:
    lines = [f"# {title}", "", "Fuentes (solo lectura):", "", *[f"- `{s}`" for s in sources], ""]
    totals: dict[tuple[str, str], RefStats] = defaultdict(RefStats)
    for lv in levels:
        for k, s in lv.refs.items():
            t = totals[k]
            t.total += s.total
            t.zero += s.zero
            t.existing += s.existing
            t.missing_values.update(s.missing_values)
    lines += [
        "## Referencias 51/71 a grupos existentes (todos los niveles)", "",
        "«Existe» = el valor aparece en la clave 57 de algún objeto del mismo nivel.", "",
        "| Trigger | Clave | Con la clave | Valor 0 | Apunta a un grupo existente | Valores que no existen |",
        "|---|---|---|---|---|---|",
    ]
    for (object_id, key), s in sorted(totals.items(), key=lambda kv: (-kv[1].total, kv[0])):
        missing = ", ".join(f"{v}×{n}" for v, n in s.missing_values.most_common(6)) or "—"
        lines.append(f"| {object_label(object_id)} | {key} | {s.total} | {s.zero} | "
                     f"{s.existing}/{s.nonzero} ({_pct(s.ratio)}) | {missing} |")

    baselines = [lv.baseline for lv in levels if lv.baseline is not None]
    if baselines:
        lines += ["", f"Azar por nivel (fracción de 1..máx. que es grupo existente): mínimo "
                  f"{_pct(min(baselines))}, máximo {_pct(max(baselines))}. Si es alto, una coincidencia "
                  "alta no distingue la hipótesis del azar."]
    for lv in (levels if per_level else []):
        lines += ["", f"## Nivel «{lv.name}»", "",
                  f"Objetos: {lv.objects} · triggers: {sum(lv.triggers.values())} · "
                  f"grupos definidos: {lv.groups} (máximo {lv.max_group}) · "
                  f"azar (número del rango que es grupo existente): {_pct(lv.baseline)}", ""]
        if lv.items:
            lines += ["Clave 80 por objeto (valores):", ""]
            all_sets = {oid: set(c) for oid, c in lv.items.items()}
            for oid, counter in sorted(lv.items.items(), key=lambda kv: -sum(kv[1].values())):
                shared = sorted({other for other, vals in all_sets.items()
                                 if other != oid and vals & set(counter)}, key=int)
                lines.append(f"- {object_label(oid)}: {dict(counter.most_common(8))}"
                             f"{' · comparte valores con ' + ', '.join(object_label(o) for o in shared) if shared else ''}")
            lines.append("")
        lines += ["| Trigger | Cantidad | Claves (presencia) | Ejemplo |", "|---|---|---|---|"]
        for oid, count in lv.triggers.most_common():
            keys = ", ".join(f"{k}:{n}" for k, n in sorted(lv.keys_by_trigger[oid].items(),
                                                          key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0))
            lines.append(f"| {object_label(oid)} | {count} | {keys} | `{lv.examples[oid][:120]}` |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Análisis de triggers y referencias (solo lectura)")
    parser.add_argument("saves", nargs="+", type=Path)
    parser.add_argument("--level")
    parser.add_argument("--label", action="append", default=[])
    parser.add_argument("--title", default="Triggers y referencias en guardados reales")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--summary", action="store_true", help="solo la tabla global")
    args = parser.parse_args(argv)
    if args.report.suffix.lower() != ".md" or any(args.report.resolve() == s.resolve() for s in args.saves):
        print("Error: el informe debe ser un .md distinto de las entradas")
        return 1
    levels = analyse_saves(args.saves, args.level)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(format_report(levels, args.label or [str(s) for s in args.saves], args.title,
                                         per_level=not args.summary),
                           encoding="utf-8")
    print(f"{len(levels)} niveles con triggers → {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
