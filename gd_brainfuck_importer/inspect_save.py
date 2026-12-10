"""Inspección de solo lectura del k4 de un nivel en un guardado de GD.

Uso:
    python -m gd_brainfuck_importer.inspect_save [--save RUTA] [--level NOMBRE]
                                                 [--output RUTA]

Importar este módulo no ejecuta nada: toda la lógica está en funciones.
"""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .level_codec import LevelContent, decode_k4_text, decode_level_k4
from .level_injector import find_level, get_level_k4
from .save_manager import decode_save_file

DEFAULT_LEVEL_NAME = "IMPORTER TEST"
DEFAULT_OUTPUT = Path("output") / "importer-test-k4-decoded.txt"


def default_save_path() -> Path:
    """Ruta por defecto del guardado (instalación de Windows)."""
    return (
        Path.home()
        / "AppData"
        / "Local"
        / "GeometryDash"
        / "CCLocalLevels.dat"
    )


@dataclass(frozen=True)
class LevelInspection:
    level_name: str
    k4_size: int
    decoded_text: str
    content: LevelContent


def inspect_level(save_path: str | Path, level_name: str) -> LevelInspection:
    """Lee el guardado y descodifica el k4 del nivel indicado.

    Lanza ValueError si no existe el nivel o no tiene k4.
    """
    root = ET.fromstring(decode_save_file(save_path))
    level = find_level(root, level_name)

    k4_data = get_level_k4(level)
    if not k4_data:
        raise ValueError("El nivel no contiene k4")

    return LevelInspection(
        level_name=level_name,
        k4_size=len(k4_data),
        decoded_text=decode_k4_text(k4_data),
        content=decode_level_k4(k4_data),
    )


def format_report(inspection: LevelInspection) -> str:
    content = inspection.content
    lines = [
        "K4 DESCODIFICADO CORRECTAMENTE",
        "=" * 50,
        f"Tamaño original: {inspection.k4_size}",
        f"Tamaño descodificado: {len(inspection.decoded_text.encode('utf-8'))}",
        f"Tamaño de los datos del editor: {len(content.editor_data)}",
        f"Objetos existentes: {len(content.objects)}",
        "",
        "INICIO DE LOS DATOS DEL EDITOR:",
        content.editor_data[:500],
        "",
        "OBJETOS EXISTENTES:",
        content.objects_data[:500],
    ]
    return "\n".join(lines)


def write_decoded(inspection: LevelInspection, output_path: str | Path) -> Path:
    """Guarda el k4 descodificado en un archivo de texto para analizarlo."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(inspection.decoded_text, encoding="utf-8")
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Descodifica el k4 de un nivel de un guardado de GD (solo lectura)"
    )
    parser.add_argument(
        "--save",
        type=Path,
        default=None,
        help="CCLocalLevels.dat (por defecto, la ruta de Windows en AppData)",
    )
    parser.add_argument("--level", default=DEFAULT_LEVEL_NAME)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    save_path = args.save if args.save is not None else default_save_path()

    try:
        inspection = inspect_level(save_path, args.level)
    except FileNotFoundError:
        print(f"No se encontró el guardado: {save_path}")
        return 1
    except ValueError as exc:
        print(f"{exc}.")
        return 1

    print(format_report(inspection))

    output = write_decoded(inspection, args.output)
    print("\nCopia de análisis guardada en:")
    print(output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
