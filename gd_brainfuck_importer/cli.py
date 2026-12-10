"""Interfaz de línea de comandos del prototipo."""

from __future__ import annotations

import argparse
from pathlib import Path

from .converter import convert_triggers
from .gd_objects import serialize_gd_objects
from .json_loader import InputFormatError, load_document, summarize

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ANTIGUO: conversión clásica de triggers JSON de gd-brainfuck en objetos GD "
        "(no funciona en el juego; usa la app o «dat_cli import-bf»)"
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        default=PROJECT_ROOT / "examples" / "gd-brainfuck-triggers.json",
        help="Archivo JSON de entrada",
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=PROJECT_ROOT / "output" / "gd-objects.txt",
        help="Archivo de salida",
    )
    parser.add_argument("--columns", type=int, default=10)
    parser.add_argument("--spacing", type=int, default=30)
    return parser


def print_summary(summary: dict[str, object]) -> None:
    print("Resumen")
    print(f"  Formato: {summary['format']}")
    print(f"  Items: {summary['items']}")
    print(f"  Grupos: {summary['groups']}")
    print(f"  Triggers: {summary['triggers']}")
    print("  Stats:")
    for trigger_type, count in summary["types"].items():
        print(f"    {trigger_type}: {count}")
    minimum, maximum = summary["id_range"]
    print(f"  Rango de IDs: {minimum}-{maximum}" if minimum is not None else "  Rango de IDs: vacío")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        document = load_document(args.input)
        print_summary(summarize(document))

        objects = convert_triggers(
            document["triggers"],
            columns=args.columns,
            spacing=args.spacing,
        )
        object_string = serialize_gd_objects(objects)

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(object_string, encoding="utf-8")
        print(f"Salida: {args.output}")
        print(f"Objetos generados: {len(objects)}")
        return 0
    except (FileNotFoundError, InputFormatError, ValueError, OSError) as exc:
        print(f"Error: {exc}")
        return 1
