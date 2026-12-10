
"""Lectura y decodificación segura de archivos de guardado de Geometry Dash."""

from __future__ import annotations

import base64
import gzip
from pathlib import Path


XOR_KEY = 11


def decode_save_file(path: str | Path) -> bytes:
    """Decodifica un archivo de guardado sin modificar el original."""
    raw = Path(path).read_bytes().strip()

    decoded = bytes(byte ^ XOR_KEY for byte in raw)

    padding = (-len(decoded)) % 4
    decoded += b"=" * padding

    compressed = base64.urlsafe_b64decode(decoded)

    return gzip.decompress(compressed)


def encode_save_data(xml_data: bytes) -> bytes:
    """Codifica datos XML para Geometry Dash, sin escribir archivos."""
    compressed = gzip.compress(xml_data, mtime=0)

    encoded = base64.urlsafe_b64encode(compressed)

    return bytes(byte ^ XOR_KEY for byte in encoded)


def inspect_save_data(xml_data: bytes) -> dict[str, object]:
    """Obtiene información básica del XML del guardado."""
    import xml.etree.ElementTree as ET

    root = ET.fromstring(xml_data)

    levels = root.findall("./dict/dict")

    return {
        "root_tag": root.tag,
        "game_version": root.get("gjver"),
        "levels_found": len(levels),
        "xml_size": len(xml_data),
    }
