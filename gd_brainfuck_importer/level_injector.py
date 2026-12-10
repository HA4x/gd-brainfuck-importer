
"""Inserción segura de objetos en un nivel de Geometry Dash."""

from __future__ import annotations

import base64
import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

from .level_codec import decode_level_k4, encode_level_k4
from .save_manager import decode_save_file, encode_save_data


def find_level(root: ET.Element, level_name: str) -> ET.Element:
    """Busca un nivel por su nombre almacenado en k2."""

    for dictionary in root.iter("d"):
        children = list(dictionary)

        for index in range(len(children) - 1):
            if (
                children[index].tag == "k"
                and children[index].text == "k2"
                and children[index + 1].text == level_name
            ):
                return dictionary

    raise ValueError(f"No se encontró el nivel: {level_name}")


def get_level_k4(level: ET.Element) -> str:
    """Obtiene el contenido k4 de un nivel."""

    children = list(level)

    for index in range(len(children) - 1):
        if children[index].tag == "k" and children[index].text == "k4":
            return children[index + 1].text or ""

    raise ValueError("El nivel no contiene k4")


def replace_level_k4(level: ET.Element, new_k4: str) -> None:
    """Sustituye exclusivamente el valor k4."""

    children = list(level)

    for index in range(len(children) - 1):
        if children[index].tag == "k" and children[index].text == "k4":
            children[index + 1].text = new_k4
            return

    raise ValueError("No se encontró k4 para sustituir")


def inject_objects(
    save_path: Path,
    output_path: Path,
    level_name: str,
    new_objects: list[str],
) -> dict:
    """Genera una copia del guardado con nuevos objetos en un nivel."""

    if save_path.resolve() == output_path.resolve():
        raise ValueError("El archivo de salida no puede ser el guardado original")

    xml_data = decode_save_file(save_path)
    root = ET.fromstring(xml_data)

    level = find_level(root, level_name)

    original_k4 = get_level_k4(level)
    original_content = decode_level_k4(original_k4)

    updated_content = original_content.replace_objects(new_objects)
    new_k4 = encode_level_k4(updated_content)

    replace_level_k4(level, new_k4)

    new_xml = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )

    encoded_save = encode_save_data(new_xml)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(encoded_save)

    # Verificación de la copia generada.
    check_xml = decode_save_file(output_path)
    check_root = ET.fromstring(check_xml)
    check_level = find_level(check_root, level_name)
    check_content = decode_level_k4(get_level_k4(check_level))

    if check_content != updated_content:
        output_path.unlink(missing_ok=True)
        raise ValueError("La verificación del guardado generado ha fallado")

    return {
        "level": level_name,
        "original_objects": len(original_content.objects),
        "new_objects": len(check_content.objects),
        "editor_data_preserved": (
            check_content.editor_data == original_content.editor_data
        ),
        "output_path": str(output_path.resolve()),
        "verified": True,
    }
