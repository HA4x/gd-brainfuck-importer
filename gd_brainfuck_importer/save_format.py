"""Detección, descodificación y codificación del formato de CCLocalLevels.dat.

Formato verificado en guardados reales de GD 2.1 (Linux + Bottles) y GD 2.2:

    XML plist  →  gzip  →  base64 «urlsafe» (con relleno '=')  →  XOR con 11

Hechos observados (no supuestos):
- Ambas versiones escriben la cabecera ``<?xml version="1.0"?>`` sin salto
  de línea antes de ``<plist ...>``.
- GD 2.2 escribe el relleno '=' cuando hace falta; GD 2.1 lo escribiría igual
  (en la copia analizada la longitud era múltiplo de 3 y no hacía falta).
- Se han encontrado copias comprimidas con zlib (``78 da``) en vez de gzip,
  pero tenían la cabecera XML de ElementTree: las escribió una herramienta,
  no el juego. Se pueden **leer**, pero al escribir siempre se usa gzip.

Formatos que se detectan pero NO se soportan: guardados de macOS (cifrados
con AES) u otros datos que no encajan con lo anterior.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import zlib
from dataclasses import dataclass

XOR_KEY = 11
GD_XML_DECLARATION = b'<?xml version="1.0"?>'

CONTAINER_XOR_BASE64 = "xor11+base64"
CONTAINER_PLAIN_XML = "xml sin codificar"

COMPRESSION_GZIP = "gzip"
COMPRESSION_ZLIB = "zlib"
COMPRESSION_NONE = "ninguna"

_BASE64_URLSAFE = frozenset(
    b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_="
)


class UnsupportedSaveFormat(ValueError):
    """El archivo no tiene un formato de guardado reconocido."""


@dataclass(frozen=True)
class SaveFormat:
    container: str
    compression: str
    padded: bool
    xml_declaration: bytes
    native: bool
    notes: tuple[str, ...] = ()

    def describe(self) -> str:
        parts = [f"contenedor: {self.container}", f"compresión: {self.compression}"]
        if self.container == CONTAINER_XOR_BASE64:
            parts.append("relleno '=': " + ("sí" if self.padded else "no"))
        parts.append(
            "formato nativo de GD" if self.native else "formato NO nativo de GD"
        )
        return ", ".join(parts)


@dataclass(frozen=True)
class DecodedSave:
    xml: bytes
    format: SaveFormat


def _xml_declaration(xml: bytes) -> bytes:
    if xml.startswith(b"<?xml"):
        end = xml.find(b"?>")
        if end != -1:
            return xml[: end + 2]
    return b""


def _decompress(data: bytes) -> tuple[bytes, str]:
    if data[:2] == b"\x1f\x8b":
        return gzip.decompress(data), COMPRESSION_GZIP
    if data[:1] == b"\x78":
        return zlib.decompress(data), COMPRESSION_ZLIB
    raise UnsupportedSaveFormat(
        "Los datos descodificados no son gzip ni zlib"
    )


def decode_save_bytes(raw: bytes) -> DecodedSave:
    """Detecta el formato y devuelve el XML. No modifica nada."""
    data = raw.strip()
    if not data:
        raise UnsupportedSaveFormat("El archivo está vacío")

    # XML sin codificar (algunas herramientas lo guardan así).
    if data.startswith(b"<?xml") or data.startswith(b"<plist"):
        return DecodedSave(
            xml=data,
            format=SaveFormat(
                container=CONTAINER_PLAIN_XML,
                compression=COMPRESSION_NONE,
                padded=False,
                xml_declaration=_xml_declaration(data),
                native=False,
                notes=("XML sin codificar: GD no guarda así sus archivos",),
            ),
        )

    xored = bytes(byte ^ XOR_KEY for byte in data)
    if not set(xored) <= _BASE64_URLSAFE:
        raise UnsupportedSaveFormat(
            "No es un guardado XOR+base64 de GD para Windows/Linux. "
            "Podría ser un guardado de macOS (cifrado con AES) u otro archivo; "
            "ese formato no está soportado."
        )

    padded = xored.endswith(b"=")
    try:
        compressed = base64.urlsafe_b64decode(xored + b"=" * (-len(xored) % 4))
    except (binascii.Error, ValueError) as exc:
        raise UnsupportedSaveFormat(f"base64 inválido: {exc}") from exc

    try:
        xml, compression = _decompress(compressed)
    except (OSError, EOFError, zlib.error) as exc:
        raise UnsupportedSaveFormat(f"No se pudo descomprimir: {exc}") from exc

    declaration = _xml_declaration(xml)
    notes: list[str] = []
    native = compression == COMPRESSION_GZIP
    if compression == COMPRESSION_ZLIB:
        notes.append("zlib: escrito por otra herramienta, no por GD")
    if declaration and declaration != GD_XML_DECLARATION:
        native = False
        notes.append(f"cabecera XML distinta de la de GD: {declaration!r}")

    return DecodedSave(
        xml=xml,
        format=SaveFormat(
            container=CONTAINER_XOR_BASE64,
            compression=compression,
            padded=padded,
            xml_declaration=declaration,
            native=native,
            notes=tuple(notes),
        ),
    )


def encode_save_bytes(xml: bytes) -> bytes:
    """Codifica en el formato nativo verificado (gzip + base64 + XOR 11)."""
    compressed = gzip.compress(xml, mtime=0)
    encoded = base64.urlsafe_b64encode(compressed)
    return bytes(byte ^ XOR_KEY for byte in encoded)
