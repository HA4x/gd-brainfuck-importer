"""Modelo de un CCLocalLevels.dat: lectura, niveles y serialización.

Estructura verificada en guardados reales (GD 2.1 y 2.2):

    <plist gjver="2.0"><dict>
      <k>LLM_01</k><d>
        <k>_isArr</k><t />
        <k>k_0</k><d> …nivel… </d>
        <k>k_1</k><d> …nivel… </d>
      </d>
      <k>LLM_02</k><i>…</i>          (34 en 2.1, 51 en 2.2)
      <k>LLM_03</k><d>…</d>          (solo visto en 2.2)
    </dict></plist>

Cada nivel es un diccionario <k>clave</k><valor>. Claves cuyo significado
está observado: k2 = nombre, k4 = contenido del nivel, k5 = autor.
Otras claves (descripción k3, etc.) se muestran pero nunca se interpretan
para modificarlas: al copiar un nivel se copian tal cual.

Hechos observados que condicionan el diseño:
- Los slots k_0, k_1… son consecutivos y el nivel creado más recientemente
  ocupa k_0 (los demás se desplazan).
- Puede haber varios niveles con el mismo nombre: se identifican por slot.
- Puede haber niveles sin k4 (nunca guardados desde el editor).
"""

from __future__ import annotations

import base64
import binascii
import copy
import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .level_codec import LevelContent, decode_level_k4, encode_level_k4
from .save_format import (
    GD_XML_DECLARATION,
    SaveFormat,
    decode_save_bytes,
    encode_save_bytes,
)

LEVELS_KEY = "LLM_01"
VERSION_KEY = "LLM_02"
NAME_KEY = "k2"
DATA_KEY = "k4"
AUTHOR_KEY = "k5"
DESCRIPTION_KEY = "k3"
SLOT_PREFIX = "k_"


class SaveStructureError(ValueError):
    """El XML no tiene la estructura esperada de CCLocalLevels."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pairs(element: ET.Element) -> list[tuple[ET.Element, ET.Element]]:
    """Pares (clave, valor) de un diccionario plist de GD."""
    children = list(element)
    return [
        (children[i], children[i + 1])
        for i in range(0, len(children) - 1, 2)
        if children[i].tag == "k"
    ]


@dataclass
class LevelEntry:
    """Un nivel del guardado. ``element`` es el <d> del XML (vivo)."""

    slot: str
    element: ET.Element

    # -- lectura de claves -------------------------------------------------
    def _value(self, key: str) -> ET.Element | None:
        for k, v in _pairs(self.element):
            if k.text == key:
                return v
        return None

    def get_text(self, key: str) -> str | None:
        value = self._value(key)
        return None if value is None else (value.text or "")

    @property
    def index(self) -> int:
        return int(self.slot[len(SLOT_PREFIX):])

    @property
    def name(self) -> str:
        return self.get_text(NAME_KEY) or ""

    @property
    def author(self) -> str:
        return self.get_text(AUTHOR_KEY) or ""

    @property
    def description(self) -> str:
        """Descripción (k3). Se intenta descodificar como base64; si no, tal cual."""
        raw = self.get_text(DESCRIPTION_KEY)
        if not raw:
            return ""
        try:
            return base64.urlsafe_b64decode(
                raw + "=" * (-len(raw) % 4)
            ).decode("utf-8")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            return raw

    @property
    def has_data(self) -> bool:
        return bool(self.get_text(DATA_KEY))

    @property
    def raw_k4(self) -> str:
        return self.get_text(DATA_KEY) or ""

    def metadata(self) -> list[tuple[str, str, str]]:
        """(clave, tipo XML, valor) de todas las claves salvo k4."""
        result = []
        for k, v in _pairs(self.element):
            if k.text == DATA_KEY:
                continue
            text = v.text or ""
            if len(v):
                text = f"<{len(v)} elementos>"
            result.append((k.text or "", v.tag, text))
        return result

    def content(self) -> LevelContent:
        raw = self.raw_k4
        if not raw:
            raise ValueError(
                f"El nivel «{self.name}» ({self.slot}) no tiene datos (k4). "
                "Ábrelo en el editor de GD y guárdalo antes de importar en él."
            )
        return decode_level_k4(raw)

    # -- escritura ---------------------------------------------------------
    def set_text(self, key: str, value: str, tag: str = "s") -> None:
        existing = self._value(key)
        if existing is not None:
            existing.text = value
            return
        # Clave nueva: se añade al final del diccionario.
        k = ET.SubElement(self.element, "k")
        k.text = key
        v = ET.SubElement(self.element, tag)
        v.text = value

    def set_content(self, content: LevelContent) -> None:
        if not self.has_data and self._value(DATA_KEY) is None:
            raise ValueError(
                f"El nivel «{self.name}» no tiene k4; no se inventa uno nuevo"
            )
        self.set_text(DATA_KEY, encode_level_k4(content))

    def snapshot(self) -> "LevelSnapshot":
        return LevelSnapshot(
            slot=self.slot,
            name=self.name,
            k4_sha256=sha256_bytes(self.raw_k4.encode("ascii")),
            element_sha256=sha256_bytes(ET.tostring(self.element)),
        )


@dataclass(frozen=True)
class LevelSnapshot:
    slot: str
    name: str
    k4_sha256: str
    element_sha256: str


class SaveFile:
    """Guardado de niveles cargado en memoria. Nunca escribe por sí mismo."""

    def __init__(
        self,
        root: ET.Element,
        fmt: SaveFormat,
        source_path: Path | None = None,
        source_sha256: str | None = None,
    ):
        self.root = root
        self.format = fmt
        self.source_path = source_path
        self.source_sha256 = source_sha256
        self._container = self._find_levels_container()

    # -- carga ---------------------------------------------------------------
    @classmethod
    def from_bytes(cls, raw: bytes, source_path: Path | None = None) -> "SaveFile":
        decoded = decode_save_bytes(raw)
        try:
            root = ET.fromstring(decoded.xml)
        except ET.ParseError as exc:
            raise SaveStructureError(f"XML inválido: {exc}") from exc
        return cls(root, decoded.format, source_path, sha256_bytes(raw))

    @classmethod
    def load(cls, path: str | Path) -> "SaveFile":
        path = Path(path)
        return cls.from_bytes(path.read_bytes(), source_path=path)

    def _find_levels_container(self) -> ET.Element:
        if self.root.tag != "plist":
            raise SaveStructureError(f"La raíz es <{self.root.tag}>, no <plist>")
        top = self.root.find("dict")
        if top is None:
            raise SaveStructureError("Falta el <dict> principal")
        for k, v in _pairs(top):
            if k.text == LEVELS_KEY:
                if v.tag != "d":
                    raise SaveStructureError(f"{LEVELS_KEY} no es un diccionario")
                return v
        raise SaveStructureError(
            f"No hay {LEVELS_KEY}: no parece un CCLocalLevels.dat "
            "(¿es un CCGameManager.dat?)"
        )

    # -- consulta --------------------------------------------------------------
    @property
    def game_version(self) -> str | None:
        top = self.root.find("dict")
        for k, v in _pairs(top):
            if k.text == VERSION_KEY:
                return v.text
        return None

    def levels(self) -> list[LevelEntry]:
        return [
            LevelEntry(slot=k.text, element=v)
            for k, v in _pairs(self._container)
            if (k.text or "").startswith(SLOT_PREFIX) and v.tag == "d"
        ]

    def level(self, slot: str) -> LevelEntry:
        for entry in self.levels():
            if entry.slot == slot:
                return entry
        raise KeyError(f"No existe el slot {slot}")

    def find_by_name(self, name: str) -> list[LevelEntry]:
        return [entry for entry in self.levels() if entry.name == name]

    def names(self) -> list[str]:
        return [entry.name for entry in self.levels()]

    def snapshot(self) -> list[LevelSnapshot]:
        return [entry.snapshot() for entry in self.levels()]

    # -- modificación ------------------------------------------------------------
    def _renumber(self) -> None:
        index = 0
        for k, v in _pairs(self._container):
            if (k.text or "").startswith(SLOT_PREFIX):
                k.text = f"{SLOT_PREFIX}{index}"
                index += 1

    def add_level(self, level_element: ET.Element) -> LevelEntry:
        """Añade una COPIA del nivel en k_0, como hace GD con un nivel nuevo."""
        new_element = copy.deepcopy(level_element)
        children = list(self._container)

        # Insertar después de <k>_isArr</k><t /> si existe.
        position = 0
        for i in range(len(children) - 1):
            if children[i].tag == "k" and children[i].text == "_isArr":
                position = i + 2
                break

        key = ET.Element("k")
        key.text = f"{SLOT_PREFIX}new"
        self._container.insert(position, key)
        self._container.insert(position + 1, new_element)
        self._renumber()
        return LevelEntry(slot=f"{SLOT_PREFIX}0", element=new_element)

    def replace_level(self, slot: str, level_element: ET.Element) -> LevelEntry:
        """Sustituye un nivel por una COPIA de otro, en el mismo slot."""
        children = list(self._container)
        for i in range(len(children) - 1):
            if children[i].tag == "k" and children[i].text == slot:
                new_element = copy.deepcopy(level_element)
                self._container.remove(children[i + 1])
                self._container.insert(i + 1, new_element)
                return LevelEntry(slot=slot, element=new_element)
        raise KeyError(f"No existe el slot {slot}")

    # -- serialización ---------------------------------------------------------
    def to_xml(self) -> bytes:
        """XML con la misma cabecera que escribe GD (``<?xml version="1.0"?>``)."""
        body = ET.tostring(self.root, encoding="unicode").encode("utf-8")
        return GD_XML_DECLARATION + body

    def to_bytes(self) -> bytes:
        """Archivo codificado en el formato nativo (gzip + base64 + XOR)."""
        return encode_save_bytes(self.to_xml())
