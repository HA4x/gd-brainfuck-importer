"""Identificadores de enlace entre objetos (clave 108).

Evidencia (reports/fase1-comparacion-inject3.md):
- En «Future Funk 2» (GD 2.1), 19 504 objetos usan 5 996 valores que ocupan
  exactamente 1–5 996, y los objetos que comparten valor están juntos.
- Al guardar el nivel, GD 2.1 renumeró los valores en orden de aparición
  (37→1, 29→2, 3→3, 33→4) conservando qué objetos los comparten.

Por tanto, solo importa la IGUALDAD entre valores, no el número. Copiar 108
tal cual puede enlazar por error un objeto importado con objetos del destino
que usen el mismo número. Renumerar los enlaces importados que choquen con
el destino conserva los conjuntos y evita esa mezcla (y GD vuelve a
compactar al guardar).

El significado exacto («objetos enlazados en el editor») sigue siendo una
hipótesis: lo que se usa aquí es solo que es un identificador por nivel.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from .group_refs import plan_remap
from .level_objects import LevelObject

KEY_LINK = "108"
# No se conoce un límite; «Future Funk 2» llega a 5 996.
MAX_LINK_ID = 2**31 - 1


def link_id(obj: LevelObject) -> int | None:
    value = obj.get(KEY_LINK)
    if value is None or not value.strip().isdigit():
        return None
    number = int(value)
    return number if number > 0 else None


def links_used(objects: Iterable[LevelObject]) -> set[int]:
    return {link for obj in objects if (link := link_id(obj)) is not None}


def link_members(objects: Iterable[LevelObject]) -> dict[int, list[int]]:
    members: dict[int, list[int]] = {}
    for obj in objects:
        link = link_id(obj)
        if link is not None:
            members.setdefault(link, []).append(obj.index)
    return members


def plan_link_remap(imported: Sequence[LevelObject], target: Sequence[LevelObject]) -> dict[int, int]:
    """Enlaces importados que coinciden con enlaces del destino → valores libres."""
    conflicts = links_used(imported) & links_used(target)
    if not conflicts:
        return {}
    reserved = links_used(imported) | links_used(target)
    return plan_remap(conflicts, reserved, max_group=MAX_LINK_ID)


def apply_link_remap(objects: Iterable[LevelObject], mapping: dict[int, int]) -> list[LevelObject]:
    result = []
    for obj in objects:
        link = link_id(obj)
        if mapping and link in mapping:
            new = obj.copy()
            new.set(KEY_LINK, str(mapping[link]))
            result.append(new)
        else:
            result.append(obj)
    return result


def partial_links(source: Sequence[LevelObject], chosen_indices: Iterable[int]) -> dict[int, int]:
    """Enlaces de los que solo se importa una parte: enlace → objetos que quedan fuera."""
    chosen = set(chosen_indices)
    result = {}
    for link, members in link_members(source).items():
        inside = [m for m in members if m in chosen]
        if inside and len(inside) < len(members):
            result[link] = len(members) - len(inside)
    return result
