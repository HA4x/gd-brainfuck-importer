"""Importación de niveles completos entre guardados (fusión segura).

Cada nivel se copia entero (todas sus claves: nombre, descripción, autor,
dificultad, canción…), sin interpretar ni cambiar nada, salvo el nombre (k2)
cuando se importa como copia. Los niveles del destino se conservan siempre.

Los niveles nuevos se colocan en k_0, como hace GD al crear un nivel
(observado). Al importar varios, el primero de la lista queda arriba.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Iterable

from .save_file import NAME_KEY, LevelEntry, SaveFile, sha256_bytes

ON_DUPLICATE_SKIP = "omitir"
ON_DUPLICATE_REPLACE = "reemplazar"
ON_DUPLICATE_COPY = "copia"
DUPLICATE_POLICIES = (ON_DUPLICATE_SKIP, ON_DUPLICATE_REPLACE, ON_DUPLICATE_COPY)


@dataclass(frozen=True)
class DuplicateInfo:
    source_slot: str
    name: str
    target_slots: tuple[str, ...]
    same_content: bool


@dataclass
class LevelImportResult:
    added: list[str] = field(default_factory=list)
    replaced: list[str] = field(default_factory=list)
    copied: list[tuple[str, str]] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def summary(self) -> list[str]:
        lines = []
        if self.added:
            lines.append("Añadidos: " + ", ".join(self.added))
        if self.copied:
            lines.append(
                "Importados como copia: "
                + ", ".join(f"{a} → {b}" for a, b in self.copied)
            )
        if self.replaced:
            lines.append("Reemplazados: " + ", ".join(self.replaced))
        if self.skipped:
            lines.append("Omitidos: " + ", ".join(self.skipped))
        return lines or ["No se ha importado ningún nivel"]


def _k4_hash(entry: LevelEntry) -> str:
    return sha256_bytes(entry.raw_k4.encode("ascii"))


def find_duplicates(
    source_entries: Iterable[LevelEntry],
    target: SaveFile,
) -> list[DuplicateInfo]:
    """Duplicado = mismo nombre (k2). Se indica si además el contenido es igual."""
    by_name: dict[str, list[LevelEntry]] = {}
    for entry in target.levels():
        by_name.setdefault(entry.name, []).append(entry)

    result = []
    for entry in source_entries:
        matches = by_name.get(entry.name, [])
        if matches:
            source_hash = _k4_hash(entry)
            result.append(DuplicateInfo(
                source_slot=entry.slot,
                name=entry.name,
                target_slots=tuple(m.slot for m in matches),
                same_content=any(_k4_hash(m) == source_hash for m in matches),
            ))
    return result


def unique_copy_name(name: str, existing: Iterable[str]) -> str:
    taken = set(existing)
    number = 2
    while f"{name} ({number})" in taken:
        number += 1
    return f"{name} ({number})"


def import_levels(
    source_entries: list[LevelEntry],
    target: SaveFile,
    policy: str = ON_DUPLICATE_SKIP,
    policies: dict[str, str] | None = None,
) -> LevelImportResult:
    """Copia niveles al guardado de destino (en memoria).

    ``policies`` permite indicar una política por slot de origen.
    """
    if policy not in DUPLICATE_POLICIES:
        raise ValueError(f"Política desconocida: {policy}")
    policies = policies or {}
    result = LevelImportResult()

    # Validar todo antes de tocar nada: la operación es todo o nada.
    for entry in source_entries:
        rule = policies.get(entry.slot, policy)
        if rule not in DUPLICATE_POLICIES:
            raise ValueError(f"Política desconocida: {rule}")
        if rule == ON_DUPLICATE_REPLACE and len(target.find_by_name(entry.name)) > 1:
            raise ValueError(
                f"Hay varios niveles llamados «{entry.name}» en el destino; "
                "no se sabe cuál reemplazar. Usa «copia»."
            )
    names = [entry.name for entry in source_entries]
    if any(names.count(n) > 1 for n in names) and policy == ON_DUPLICATE_REPLACE:
        raise ValueError("La selección contiene varios niveles con el mismo nombre")

    # Se insertan en orden inverso para que el primero quede en k_0.
    for entry in reversed(source_entries):
        rule = policies.get(entry.slot, policy)
        if rule not in DUPLICATE_POLICIES:
            raise ValueError(f"Política desconocida: {rule}")
        matches = target.find_by_name(entry.name)

        if not matches:
            target.add_level(entry.element)
            result.added.append(entry.name)
        elif rule == ON_DUPLICATE_SKIP:
            result.skipped.append(entry.name)
        elif rule == ON_DUPLICATE_REPLACE:
            if len(matches) > 1:
                raise ValueError(
                    f"Hay {len(matches)} niveles llamados «{entry.name}» en el "
                    "destino; no se sabe cuál reemplazar. Usa «copia»."
                )
            target.replace_level(matches[0].slot, entry.element)
            result.replaced.append(entry.name)
        else:
            new_name = unique_copy_name(entry.name, target.names())
            element = copy.deepcopy(entry.element)
            LevelEntry(slot="", element=element).set_text(NAME_KEY, new_name)
            target.add_level(element)
            result.copied.append((entry.name, new_name))

    for name_list in (result.added, result.skipped, result.replaced):
        name_list.reverse()
    result.copied.reverse()
    return result
