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


def all_objects() -> list[str]:
    return [raw for case in CASES for raw in case.objects]


def report(build_sha: str, output: Path, input_path: Path, input_sha: str, slot: str,
           checks: list[Check], commit: str) -> str:
    ok = all(c.ok for c in checks)
    lines = [
        "# Prueba mínima de triggers (inject5)", "",
        f"- Fecha: {_dt.datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- Código: commit `{commit}`" if commit else "- Código: (sin indicar)",
        f"- Entrada (copia): `{input_path}` · SHA-256 `{input_sha}`",
        f"- Salida: `{output}` · SHA-256 `{build_sha}`",
        f"- Nivel: `{slot}` · objetos: {len(all_objects())}",
        "", "## Comprobaciones automáticas", "", "| Resultado | Comprobación |", "|---|---|",
        *[f"| {'OK' if c.ok else 'FALLO'} | {c.text} |" for c in checks],
        "", f"**Resultado: {'VÁLIDO' if ok else 'NO VÁLIDO'}** ({sum(c.ok for c in checks)}/{len(checks)})",
        "", "## Casos (anota «Observado» jugando el nivel desde el principio)", "",
        "| Caso | Qué se prueba | Objetos (texto exacto) | Qué mirar | Observado |", "|---|---|---|---|---|",
    ]
    for case in CASES:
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
    args = parser.parse_args(argv)
    if args.output.exists():
        print(f"Error: {args.output} ya existe; no se sobrescribe")
        return 1
    input_sha = sha256_file(args.input)
    input_bytes = args.input.read_bytes()
    try:
        _ws, slot, objects, path, sha = build_objects_test(args.input, args.target_level,
                                                           all_objects(), args.output)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    checks = verify_build(input_bytes, args.output.read_bytes(), slot, objects)
    checks.append(Check(sha256_file(args.input) == input_sha, "la entrada no ha cambiado (SHA-256)"))
    text = report(sha, path, args.input, input_sha, slot, checks, args.commit)
    args.report.write_text(text, encoding="utf-8")
    Path(str(args.output) + ".sha256").write_text(f"{sha}  {args.output.name}\n", encoding="utf-8")
    print(text)
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
