"""Lectura y decodificación segura de archivos de guardado de Geometry Dash.

API histórica; la detección del formato vive en ``save_format``.
"""

from __future__ import annotations

from pathlib import Path

from .save_format import XOR_KEY, decode_save_bytes, encode_save_bytes

__all__ = ["XOR_KEY", "decode_save_file", "encode_save_data", "inspect_save_data"]


def decode_save_file(path: str | Path) -> bytes:
    """Decodifica un archivo de guardado sin modificar el original.

    Acepta el formato nativo (XOR + base64 + gzip) y, además, las variantes
    detectables (zlib o XML sin codificar).
    """
    return decode_save_bytes(Path(path).read_bytes()).xml


def encode_save_data(xml_data: bytes) -> bytes:
    """Codifica datos XML para Geometry Dash, sin escribir archivos."""
    return encode_save_bytes(xml_data)


def inspect_save_data(xml_data: bytes) -> dict[str, object]:
    """Obtiene información básica del XML del guardado."""
    import xml.etree.ElementTree as ET

    root = ET.fromstring(xml_data)

    # Los niveles están en <dict><k>LLM_01</k><d> … <k>k_N</k><d>…</d></d>.
    levels = 0
    top = root.find("dict")
    if top is not None:
        children = list(top)
        for index in range(len(children) - 1):
            if children[index].tag == "k" and children[index].text == "LLM_01":
                container = list(children[index + 1])
                levels = sum(
                    1
                    for i in range(len(container) - 1)
                    if container[i].tag == "k"
                    and (container[i].text or "").startswith("k_")
                )
                break

    return {
        "root_tag": root.tag,
        "game_version": root.get("gjver"),
        "levels_found": levels,
        "xml_size": len(xml_data),
    }
