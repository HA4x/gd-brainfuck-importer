
"""Codificación y descodificación del contenido k4 de Geometry Dash."""

from __future__ import annotations

import base64
import gzip
from dataclasses import dataclass, field


@dataclass(frozen=True)
class LevelContent:
    editor_data: str
    objects_data: str
    # GD guarda los niveles vacíos como «datos_editor;» (observado en 2.1).
    # Se recuerda si había separador para no perderlo al volver a guardar.
    # No interviene en las comparaciones.
    has_separator: bool = field(default=True, compare=False)

    @property
    def objects(self) -> list[str]:
        return [
            obj
            for obj in self.objects_data.split(";")
            if obj
        ]

    def replace_objects(self, objects: list[str]) -> "LevelContent":
        return LevelContent(
            editor_data=self.editor_data,
            objects_data=";".join(objects) + (";" if objects else ""),
        )

    def serialize(self) -> str:
        if not self.objects_data:
            return self.editor_data + (";" if self.has_separator else "")

        return self.editor_data + ";" + self.objects_data


def decode_k4_text(encoded: str) -> str:
    """Descodifica el k4 (base64 + gzip) y devuelve el texto sin procesar."""

    data = encoded.encode("ascii")
    data += b"=" * (-len(data) % 4)

    compressed = base64.urlsafe_b64decode(data)
    decoded = gzip.decompress(compressed)
    return decoded.decode("utf-8")


def decode_level_k4(encoded: str) -> LevelContent:
    """Descodifica el k4 de un nivel de Geometry Dash."""

    return parse_level_text(decode_k4_text(encoded))


def parse_level_text(content: str) -> LevelContent:
    """Separa el texto descodificado en datos del editor y objetos."""

    # Permitir niveles sin objetos.
    if ";" not in content:
        return LevelContent(
            editor_data=content,
            objects_data="",
            has_separator=False,
        )

    editor_data, objects_data = content.split(";", 1)

    return LevelContent(
        editor_data=editor_data,
        objects_data=objects_data,
    )


def encode_level_k4(level: LevelContent) -> str:
    """Codifica el contenido de un nivel en formato k4."""

    raw = level.serialize().encode("utf-8")
    compressed = gzip.compress(raw, mtime=0)

    # GD escribe el k4 con relleno '=' (observado en todos los k4 de
    # guardados reales de 2.1 y 2.2: longitud siempre múltiplo de 4).
    return base64.urlsafe_b64encode(compressed).decode("ascii")
