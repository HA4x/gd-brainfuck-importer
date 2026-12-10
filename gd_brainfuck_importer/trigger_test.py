"""Prueba mínima de triggers con efectos visibles (fase 4, inject5).

Cada caso mueve o hace desaparecer un bloque concreto, junto a un bloque de
control al que nada apunta. Los triggers usan exactamente las claves y la
forma de los que escribe GD 2.1 (Future Funk 2 y brainfcktest): todos llevan
36,1; un Move lleva 28/29/10/30/85; un Toggle solo 51 (y 56 si activa).

Qué se pone a prueba (hipótesis, nada verificado):
- 51 = grupo objetivo; 57 = grupos del bloque.
- Toggle (1049) sin 56 desactiva el grupo.
- Move (901): 28/29 desplazamiento, 10 duración.
- Spawn (1268) activa un grupo; 62 = «spawn triggered» (no se activa al pasar).
- Pickup (1817) suma 77 al item 80; Count (1611) actúa sobre 51 cuando el
  item 80 llega a 77 (sin 56: desactiva).

La prueba describe qué observar; el usuario anota lo que ve.
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
from dataclasses import dataclass
from pathlib import Path

from .import_check import Check, verify_build
from .property_test import build_objects_test
from .safe_io import sha256_file

TRIGGER_X = 300      # columna de triggers que se activan al pasar
BLOCK_Y = 165        # bloques flotando (el jugador pasa por debajo)


@dataclass(frozen=True)
class TriggerCase:
    name: str
    tests: str
    objects: tuple[str, ...]
    look: str


def _label(x: float, text: str) -> str:
    encoded = base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii")
    return f"1,914,2,{x:g},3,{BLOCK_Y + 45},31,{encoded}"


CASES: tuple[TriggerCase, ...] = (
    TriggerCase(
        "A", "Toggle (1049): 51 grupo objetivo, sin 56",
        (f"1,1049,2,{TRIGGER_X},3,45,36,1,51,1", f"1,1,2,600,3,{BLOCK_Y},57,1", _label(600, "A")),
        "¿El bloque A desaparece? ¿Cuándo (al pasar x=300 / nunca)?",
    ),
    TriggerCase(
        "B", "Move (901): 51, 28=0, 29=60, 10=0.5",
        (f"1,901,2,{TRIGGER_X},3,75,36,1,51,2,28,0,29,60,10,0.5,30,0,85,2",
         f"1,1,2,720,3,{BLOCK_Y},57,2", _label(720, "B")),
        "¿El bloque B se mueve? ¿Hacia dónde, cuántos bloques y en cuánto tiempo aproximado?",
    ),
    TriggerCase(
        "C", "Spawn (1268) → grupo 3 que contiene un Toggle con 62=1 → bloque C",
        (f"1,1268,2,{TRIGGER_X},3,105,36,1,51,3",
         "1,1049,2,3000,3,45,57,3,62,1,36,1,51,4",
         f"1,1,2,1500,3,{BLOCK_Y},57,4", _label(1500, "C")),
        "¿El bloque C ya ha desaparecido cuando aparece en pantalla? ¿O sigue al pasar el jugador?",
    ),
    TriggerCase(
        "D", "Count (1611) item 7 = 3 → grupo 5; Pickup (1817) item 7 += 3",
        (f"1,1611,2,{TRIGGER_X - 20},3,135,36,1,51,5,80,7,77,3",
         f"1,1817,2,{TRIGGER_X},3,135,36,1,80,7,77,3",
         f"1,1,2,900,3,{BLOCK_Y},57,5", _label(900, "D")),
        "¿El bloque D desaparece? ¿Cuándo?",
    ),
    TriggerCase(
        "E", "control de D: Count sobre el item 8, que nadie modifica → grupo 6",
        (f"1,1611,2,{TRIGGER_X - 20},3,165,36,1,51,6,80,8,77,3",
         f"1,1,2,1020,3,{BLOCK_Y},57,6", _label(1020, "E")),
        "El bloque E debería comportarse distinto de D si Count depende del item. ¿Qué hace?",
    ),
    TriggerCase(
        "F", "control general: bloque sin grupo, nada apunta a él",
        (f"1,1,2,1620,3,{BLOCK_Y}", _label(1620, "F")),
        "¿El bloque F sigue en su sitio todo el tiempo?",
    ),
)


# --------------------------------------------------------------------------
# inject6: mismos casos, pero visibles al jugar (lección de inject5)
# --------------------------------------------------------------------------
# En inject5 todos los triggers estaban en x = 280–300 y los bloques hasta
# 1 300 unidades más adelante: los efectos ocurrían fuera de pantalla, y las
# etiquetas (45 unidades por encima) se confundían con los bloques al
# seleccionarlos. Aquí cada caso tiene su trigger 150 unidades antes de su
# bloque, los casos están separados 450 unidades y las etiquetas, 60 por
# encima. Las claves de cada trigger son las mismas que en inject5 (ya
# vistas en el editor de GD 2.1).
V2_BLOCK_Y = 105
V2_LABEL_DY = 60


def _label_v2(x: float, text: str) -> str:
    encoded = base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii")
    return f"1,914,2,{x:g},3,{V2_BLOCK_Y + V2_LABEL_DY},31,{encoded}"


def _block_v2(x: float, group: int | None) -> str:
    return f"1,1,2,{x:g},3,{V2_BLOCK_Y}" + (f",57,{group}" if group else "")


CASES_V2: tuple[TriggerCase, ...] = (
    TriggerCase(
        "A", "Toggle (1049): 51=1, sin 56 → bloque A (57=1)",
        ("1,1049,2,450,3,15,36,1,51,1", _block_v2(600, 1), _label_v2(600, "A")),
        "Al pasar el jugador por x ≈ 450 (A está en pantalla): ¿A desaparece?",
    ),
    TriggerCase(
        "B", "Move (901): 51=2, 28=0, 29=60 (editor: Move Y 20), 10=0.5 → bloque B",
        ("1,901,2,900,3,15,36,1,51,2,28,0,29,60,10,0.5,30,0,85,2", _block_v2(1050, 2), _label_v2(1050, "B")),
        "¿B se mueve? ¿Hacia dónde y cuántos bloques (cuadrados del tamaño de B)? ¿Tarda medio segundo?",
    ),
    TriggerCase(
        "C", "Spawn (1268) 51=3 → grupo 3 = Toggle con 62=1 al final (x=4200) → bloque C (57=4)",
        ("1,1268,2,1350,3,15,36,1,51,3", "1,1049,2,4200,3,15,57,3,62,1,36,1,51,4",
         _block_v2(1500, 4), _label_v2(1500, "C")),
        "Al pasar por x ≈ 1350: ¿C desaparece en ese momento, al final del nivel o nunca?",
    ),
    TriggerCase(
        "D", "Count (1611) item 7 = 3 → grupo 5; Pickup (1817) item 7 += 3 → bloque D",
        ("1,1611,2,1780,3,15,36,1,51,5,80,7,77,3", "1,1817,2,1800,3,15,36,1,80,7,77,3",
         _block_v2(1950, 5), _label_v2(1950, "D")),
        "Al pasar por x ≈ 1800: ¿D desaparece?",
    ),
    TriggerCase(
        "E", "control de D: Count sobre el item 8 (nadie lo cambia) → bloque E",
        ("1,1611,2,2230,3,15,36,1,51,6,80,8,77,3", _block_v2(2400, 6), _label_v2(2400, "E")),
        "¿E se queda? (si desaparece, el Count no depende del item)",
    ),
    TriggerCase(
        "F", "control general: bloque sin grupo",
        (_block_v2(2850, None), _label_v2(2850, "F")),
        "¿F se queda siempre?",
    ),
)

SUITES = {"inject5": CASES, "inject6": CASES_V2}


def all_objects(cases: tuple[TriggerCase, ...] = CASES) -> list[str]:
    return [raw for case in cases for raw in case.objects]


def report(build_sha: str, output: Path, input_path: Path, input_sha: str, slot: str,
           checks: list[Check], commit: str, cases: tuple[TriggerCase, ...] = CASES,
           title: str = "inject5") -> str:
    ok = all(c.ok for c in checks)
    lines = [
        f"# Prueba mínima de triggers ({title})", "",
        f"- Fecha: {_dt.datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- Código: commit `{commit}`" if commit else "- Código: (sin indicar)",
        f"- Entrada (copia): `{input_path}` · SHA-256 `{input_sha}`",
        f"- Salida: `{output}` · SHA-256 `{build_sha}`",
        f"- Nivel: `{slot}` · objetos: {len(all_objects(cases))}",
        "", "## Comprobaciones automáticas", "", "| Resultado | Comprobación |", "|---|---|",
        *[f"| {'OK' if c.ok else 'FALLO'} | {c.text} |" for c in checks],
        "", f"**Resultado: {'VÁLIDO' if ok else 'NO VÁLIDO'}** ({sum(c.ok for c in checks)}/{len(checks)})",
        "", "## Casos (anota «Observado» jugando el nivel desde el principio)", "",
        "| Caso | Qué se prueba | Objetos (texto exacto) | Qué mirar | Observado |", "|---|---|---|---|---|",
    ]
    for case in cases:
        objs = "<br>".join(f"`{o}`" for o in case.objects if not o.startswith("1,914,"))
        lines.append(f"| {case.name} | {case.tests} | {objs} | {case.look} | |")
    lines += [
        "", "Cada bloque lleva encima una etiqueta de texto con su letra.",
        "", "## Después de jugar", "",
        "No hace falta guardar el nivel. Si se abre en el editor, conviene comprobar en",
        "Edit Object de cada trigger que los campos coinciden con la tabla (grupo objetivo,",
        "Item ID, Count, Move X/Y, tiempo, Spawn Triggered…).",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba mínima de triggers")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--input", type=Path, required=True)
    b.add_argument("--target-level", required=True)
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--report", type=Path, required=True)
    b.add_argument("--commit", default="")
    b.add_argument("--suite", choices=sorted(SUITES), default="inject5")
    args = parser.parse_args(argv)
    cases = SUITES[args.suite]
    if args.output.exists():
        print(f"Error: {args.output} ya existe; no se sobrescribe")
        return 1
    input_sha = sha256_file(args.input)
    input_bytes = args.input.read_bytes()
    try:
        _ws, slot, objects, path, sha = build_objects_test(args.input, args.target_level,
                                                           all_objects(cases), args.output)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    checks = verify_build(input_bytes, args.output.read_bytes(), slot, objects)
    checks.append(Check(sha256_file(args.input) == input_sha, "la entrada no ha cambiado (SHA-256)"))
    text = report(sha, path, args.input, input_sha, slot, checks, args.commit, cases, args.suite)
    args.report.write_text(text, encoding="utf-8")
    Path(str(args.output) + ".sha256").write_text(f"{sha}  {args.output.name}\n", encoding="utf-8")
    print(text)
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
