"""Utilidades compartidas por los tests: fixtures y guardados sintéticos."""

from __future__ import annotations

import os
from pathlib import Path
from xml.sax.saxutils import escape

from gd_brainfuck_importer.level_codec import LevelContent, encode_level_k4
from gd_brainfuck_importer.save_manager import encode_save_data

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
REAL_LEVEL_FIXTURE = FIXTURES_DIR / "importer-test-k4-decoded.txt"
REAL_LEVEL_NAME = "IMPORTER TEST"

# Ruta opcional a un CCLocalLevels.dat real (nunca se modifica).
REAL_SAVE_ENV = "GD_SAVE_PATH"


def load_real_level_content() -> LevelContent:
    """Contenido k4 real (descodificado) del nivel IMPORTER TEST."""
    text = REAL_LEVEL_FIXTURE.read_text(encoding="utf-8")
    editor_data, objects_data = text.split(";", 1)
    return LevelContent(editor_data=editor_data, objects_data=objects_data)


def _level_dict(name: str, k4: str) -> str:
    return (
        "<d>"
        "<k>kCEK</k><i>4</i>"
        f"<k>k2</k><s>{escape(name)}</s>"
        f"<k>k4</k><s>{k4}</s>"
        "<k>k13</k><t />"
        "</d>"
    )


def build_save_xml(levels: dict[str, LevelContent]) -> bytes:
    """Construye un XML con la estructura de CCLocalLevels.dat."""
    entries = "".join(
        f"<k>k_{index}</k>{_level_dict(name, encode_level_k4(content))}"
        for index, (name, content) in enumerate(levels.items())
    )
    xml = (
        '<?xml version="1.0"?><plist version="1.0" gjver="2.0"><dict>'
        f"<k>LLM_01</k><d><k>_isArr</k><t />{entries}</d>"
        "<k>LLM_02</k><i>2</i>"
        "</dict></plist>"
    )
    return xml.encode("utf-8")


def write_synthetic_save(path: Path, levels: dict[str, LevelContent]) -> Path:
    """Escribe un guardado sintético codificado (XOR + base64 + gzip)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode_save_data(build_save_xml(levels)))
    return path


def real_save_path() -> Path | None:
    """Guardado real indicado por GD_SAVE_PATH, si existe."""
    value = os.environ.get(REAL_SAVE_ENV)
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_file() else None
