"""Prueba controlada del SIGNIFICADO de claves de objetos (fase 3).

inject3 demostró que GD 2.1 conserva los valores; no qué significan. Aquí
cada caso es un objeto base (solo ID y posición, como el bloque aceptado en
inject2) más UNA clave, junto a su objeto de control sin esa clave, de modo
que cualquier diferencia que vea el usuario en el juego se deba a esa clave.

Solo se usan valores con el mismo formato que los observados en guardados
reales de GD 2.1 (reports/fase3-claves-gd21.md). La columna «qué mirar»
describe qué observar, no el resultado esperado: el usuario anota lo que ve
y solo entonces se actualiza el estado de la clave en gd_keys.

    python -m gd_brainfuck_importer.property_test build --input COPIA.dat \
        --target-level "BF IMPORT TEST 21" --output output/X.dat --report output/X.md
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .import_check import _single, verify_build
from .level_objects import LevelObject, format_number
from .object_importer import POSITION_AT, ImportOptions
from .safe_io import sha256_file
from .workspace import Workspace


@dataclass(frozen=True)
class Case:
    number: int
    key: str            # clave que se prueba ("" = control)
    base: str           # objeto base: "1,ID" (sin posición)
    extra: tuple[tuple[str, str], ...]
    look: str           # qué mirar (sin suponer el resultado)


BLOCK = "1,1"       # bloque básico (inject2)
SPIKE = "1,8"       # pincho: 44 en el guardado de 2.1
DECOR_A = "1,1270"  # aparecen con la clave 4 en Future Funk 2
DECOR_B = "1,693"

# Casos agrupados por filas; en cada fila el primero es el control.
ROWS: tuple[tuple[Case, ...], ...] = (
    (
        Case(1, "", SPIKE, (), "control: orientación del pincho sin claves"),
        Case(2, "6", SPIKE, (("6", "90"),), "orientación respecto al 1 (anota el sentido del giro)"),
        Case(3, "6", SPIKE, (("6", "180"),), "orientación respecto al 1"),
        Case(4, "6", SPIKE, (("6", "-90"),), "orientación respecto al 1 y al 2"),
        Case(5, "5", SPIKE, (("5", "1"),), "orientación respecto al 1; casillas Flip en Edit Object"),
    ),
    (
        Case(6, "", BLOCK, (), "control: tamaño del bloque"),
        Case(7, "32", BLOCK, (("32", "2"),), "tamaño respecto al 6; valor de Scale en el editor"),
        Case(8, "32", BLOCK, (("32", "0.5"),), "tamaño respecto al 6; valor de Scale en el editor"),
    ),
    (
        Case(9, "", DECOR_A, (), "control: aspecto del objeto 1270"),
        Case(10, "4", DECOR_A, (("4", "1"),), "aspecto respecto al 9; casillas Flip en Edit Object"),
        Case(11, "", DECOR_B, (), "control: aspecto del objeto 693"),
        Case(12, "4", DECOR_B, (("4", "1"),), "aspecto respecto al 11; casillas Flip en Edit Object"),
    ),
    (
        Case(13, "", BLOCK, (), "control: Edit Object (colores) y Edit Group de un bloque sin claves"),
        Case(14, "21", BLOCK, (("21", "3"),), "Edit Object → números de canal de color"),
        Case(15, "22", BLOCK, (("22", "4"),), "Edit Object → números de canal de color"),
        Case(16, "41+43", BLOCK, (("21", "3"), ("41", "1"), ("43", "180a1a1a0a0")),
             "Edit Object → HSV del color principal (valores mostrados)"),
        Case(17, "57", BLOCK, (("57", "5"),), "Edit Group → grupos"),
        Case(18, "57", BLOCK, (("57", "5.6"),), "Edit Group → grupos"),
    ),
    (
        Case(19, "", BLOCK, (), "control: Edit Group (capas y casillas)"),
        Case(20, "20", BLOCK, (("20", "3"),), "Edit Group → capas / Editor layer"),
        Case(21, "61", BLOCK, (("61", "4"),), "Edit Group → capas / Editor layer"),
        Case(22, "24", BLOCK, (("24", "-3"),), "Edit Group → Z layer / Z order"),
        Case(23, "25", BLOCK, (("25", "7"),), "Edit Group → Z layer / Z order"),
        Case(24, "64", BLOCK, (("64", "1"),), "casillas de Edit Group / Edit Object distintas del 19"),
        Case(25, "67", BLOCK, (("67", "1"),), "casillas de Edit Group / Edit Object distintas del 19"),
        Case(26, "103", BLOCK, (("103", "1"),), "casillas de Edit Group / Edit Object distintas del 19"),
    ),
    (
        Case(27, "108", BLOCK, (("108", "1"),), "al seleccionar el 27 en el editor, ¿se selecciona también el 28?"),
        Case(28, "108", BLOCK, (("108", "1"),), "al seleccionar el 28, ¿se selecciona también el 27?"),
        Case(29, "", BLOCK, (), "control: al seleccionarlo, solo se selecciona él"),
    ),
)

START_X = 165.0
ROW_STEP_Y = 150.0
START_Y = 105.0
COLUMN_STEP_X = 120.0
LABEL_OFFSET_Y = 45.0


def _label_text(number: int) -> str:
    return base64.urlsafe_b64encode(str(number).encode("ascii")).decode("ascii")


def case_object(case: Case, x: float, y: float) -> LevelObject:
    raw = f"{case.base},2,{format_number(x)},3,{format_number(y)}"
    raw += "".join(f",{k},{v}" for k, v in case.extra)
    return LevelObject.parse(raw)


def label_object(case: Case, x: float, y: float) -> LevelObject:
    # Texto (914 + 31 en base64): ambos vistos en el juego en inject3.
    return LevelObject.parse(f"1,914,2,{format_number(x)},3,{format_number(y + LABEL_OFFSET_Y)},"
                             f"31,{_label_text(case.number)}")


def layout(rows: Sequence[Sequence[Case]] = ROWS) -> list[tuple[Case, float, float]]:
    placed = []
    for r, row in enumerate(rows):
        y = START_Y + r * ROW_STEP_Y
        for c, case in enumerate(row):
            placed.append((case, START_X + c * COLUMN_STEP_X, y))
    return placed


@dataclass
class PropertyBuild:
    ws: Workspace
    target_slot: str
    placed: list[tuple[Case, float, float]]
    expected: list[LevelObject]
    output: Path
    sha256: str


def build_objects_test(input_path: Path, target_level: str, raw_objects: Sequence[str],
                       output: Path) -> tuple[Workspace, str, list[LevelObject], Path, str]:
    """Añade objetos ya posicionados a un nivel VACÍO con el flujo normal.

    Sin remapeos (el nivel está vacío: no hay conflictos posibles) y sin
    mover nada: el resultado debe ser exactamente estos objetos, en orden.
    """
    ws = Workspace.open(input_path)
    target = _single(ws.save, target_level)
    if target.content().objects:
        raise ValueError(f"El nivel «{target_level}» ya tiene objetos; usa un nivel vacío")
    objects = [LevelObject.parse(raw, i) for i, raw in enumerate(raw_objects)]
    plan = ws.plan_objects(objects, [o.index for o in objects], target.slot,
                           ImportOptions(include_dependencies=False, remap_links=False))
    if plan.count != len(objects) or plan.dx or plan.dy or plan.remap or plan.link_remap:
        raise ValueError("El plan no coincide con los objetos de la prueba")
    if [o.serialize() for o in plan.objects_to_add] != list(raw_objects):
        raise ValueError("El plan ha modificado algún objeto")
    ws.apply_objects(plan, target.slot)
    result = ws.save_copy(output)
    return ws, target.slot, objects, result.path, result.sha256


def build_property_test(input_path: Path, target_level: str, output: Path,
                        labels: bool = True) -> PropertyBuild:
    placed = layout()
    raws: list[str] = []
    for case, x, y in placed:
        raws.append(case_object(case, x, y).serialize())
        if labels:
            raws.append(label_object(case, x, y).serialize())
    ws, slot, objects, path, sha = build_objects_test(input_path, target_level, raws, output)
    return PropertyBuild(ws, slot, placed, objects, path, sha)


def build_report(build: PropertyBuild, input_path: Path, checks, input_sha: str, commit: str) -> str:
    ok = all(c.ok for c in checks)
    lines = [
        "# Prueba controlada del significado de claves (inject4)", "",
        f"- Fecha: {_dt.datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- Código: commit `{commit}`" if commit else "- Código: (sin indicar)",
        f"- Entrada (copia): `{input_path}` · SHA-256 `{input_sha}`",
        f"- Salida: `{build.output}` · SHA-256 `{build.sha256}`",
        f"- Nivel: `{build.target_slot}` · objetos: {len(build.expected)} "
        f"({len(build.placed)} casos + {len(build.expected) - len(build.placed)} etiquetas de texto con el número del caso)",
        "",
        "Cada caso es un objeto base (solo ID y posición) más una clave, junto a un control",
        "sin ella. La tabla dice **qué mirar**, no qué debería pasar: anota lo que veas.",
        "", "## Comprobaciones automáticas", "", "| Resultado | Comprobación |", "|---|---|",
        *[f"| {'OK' if c.ok else 'FALLO'} | {c.text} |" for c in checks],
        "", f"**Resultado: {'VÁLIDO' if ok else 'NO VÁLIDO'}** ({sum(c.ok for c in checks)}/{len(checks)})",
        "", "## Casos (anota la columna «Observado»)", "",
        "| Caso | Clave probada | Objeto (texto exacto) | X, Y | Qué mirar | Observado |",
        "|---|---|---|---|---|---|",
    ]
    for case, x, y in build.placed:
        raw = case_object(case, x, y).serialize()
        lines.append(f"| {case.number} | {case.key or 'control'} | `{raw}` | "
                     f"{format_number(x)}, {format_number(y)} | {case.look} | |")
    lines += [
        "", "## Hipótesis que se ponen a prueba (no verificadas)", "",
        "6 rotación · 4/5 volteo X/Y · 32 escala · 21/22 canales de color principal/secundario ·",
        "41+43 HSV · 57 grupos · 20/61 capas de editor · 24/25 capa Z / orden Z · 64/67/103 desconocidas ·",
        "108 enlace entre objetos. Las etiquetas usan 914+31 (texto), que se vio en el juego en inject3.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba controlada del significado de claves")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--input", type=Path, required=True)
    b.add_argument("--target-level", required=True)
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--report", type=Path, required=True)
    b.add_argument("--commit", default="")
    args = parser.parse_args(argv)

    if args.output.exists():
        print(f"Error: {args.output} ya existe; no se sobrescribe")
        return 1
    input_sha = sha256_file(args.input)
    input_bytes = args.input.read_bytes()
    try:
        build = build_property_test(args.input, args.target_level, args.output)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    checks = verify_build(input_bytes, args.output.read_bytes(), build.target_slot, build.expected)
    from .import_check import Check
    checks.append(Check(sha256_file(args.input) == input_sha, "la entrada no ha cambiado (SHA-256)"))
    report = build_report(build, args.input, checks, input_sha, args.commit)
    args.report.write_text(report, encoding="utf-8")
    Path(str(args.output) + ".sha256").write_text(f"{build.sha256}  {args.output.name}\n", encoding="utf-8")
    print(report)
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
