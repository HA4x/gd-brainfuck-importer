"""Referencias entre objetos a través de grupos, conflictos y remapeo.

Todo lo que depende del significado de 57/51/71 es HIPÓTESIS (ver gd_keys).
- Detectar referencias y conflictos solo lee: siempre se puede hacer.
- Remapear grupos modifica objetos: solo se hace si el usuario lo pide.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .gd_keys import GROUP_REFERENCE_KEYS, GROUP_REFERENCE_OBJECTS, KEY_GROUPS
from .level_objects import LevelObject, format_group_list, parse_group_list

# Límites de ID de grupo. 2.2 admite hasta 9999; 2.1 hasta 999 (hipótesis,
# no verificado en el juego). Se usa la versión del guardado para avisar.
MAX_GROUP_ID_22 = 9999
MAX_GROUP_ID_21 = 999
LLM_02_GD_21 = 34  # valor observado en un guardado de GD 2.1


def default_max_group(game_version: str | None) -> int:
    try:
        version = int(game_version or "")
    except ValueError:
        return MAX_GROUP_ID_22
    return MAX_GROUP_ID_21 if version <= LLM_02_GD_21 else MAX_GROUP_ID_22


@dataclass(frozen=True)
class GroupReference:
    object_index: int
    key: str
    group: int


@dataclass(frozen=True)
class UnknownReference:
    object_index: int
    key: str
    value: str
    reason: str


def _int(value: str | None) -> int | None:
    if value is None or not value.strip().lstrip("-").isdigit():
        return None
    return int(value)


def references_of(obj: LevelObject) -> tuple[list[GroupReference], list[UnknownReference]]:
    """Referencias a grupos que hace un objeto (según la hipótesis)."""
    refs: list[GroupReference] = []
    unknown: list[UnknownReference] = []
    object_id = obj.object_id

    for key in GROUP_REFERENCE_KEYS:
        value = obj.get(key)
        if value is None:
            continue
        group = _int(value)
        if object_id not in GROUP_REFERENCE_OBJECTS:
            unknown.append(UnknownReference(
                obj.index, key, value,
                f"la clave {key} en el objeto {object_id} tiene significado desconocido",
            ))
            continue
        if object_id == "1006" and key == "51" and obj.get("52") != "1":
            # Evidencia (reports/fase4-triggers-gd21.md): sin 52, 51 toma
            # valores de canal de color (1000–1009 o canales usados por 21/22);
            # con 52=1 es siempre un grupo existente. No verificado en el juego.
            unknown.append(UnknownReference(
                obj.index, key, value,
                "Pulse sin 52=1: 51 sería un canal de color, no un grupo",
            ))
            continue
        if group is None:
            unknown.append(UnknownReference(obj.index, key, value, "valor no entero"))
            continue
        if group > 0:
            refs.append(GroupReference(obj.index, key, group))
    return refs, unknown


def groups_defined(objects: Iterable[LevelObject]) -> dict[int, list[int]]:
    """Grupo → índices de los objetos que pertenecen a él (clave 57)."""
    result: dict[int, list[int]] = {}
    for obj in objects:
        for group in obj.groups:
            result.setdefault(group, []).append(obj.index)
    return result


def groups_used(objects: Iterable[LevelObject]) -> set[int]:
    """Todos los grupos que aparecen (pertenencia o referencia)."""
    used: set[int] = set()
    for obj in objects:
        used.update(obj.groups)
        refs, _ = references_of(obj)
        used.update(ref.group for ref in refs)
    return used


# --------------------------------------------------------------------------
# Dependencias
# --------------------------------------------------------------------------

@dataclass
class DependencyReport:
    selected: list[int]
    added: list[int] = field(default_factory=list)
    missing_groups: dict[int, list[int]] = field(default_factory=dict)
    not_included: dict[int, list[int]] = field(default_factory=dict)
    incoming: dict[int, list[int]] = field(default_factory=dict)
    unknown: list[UnknownReference] = field(default_factory=list)

    @property
    def final(self) -> list[int]:
        return sorted(set(self.selected) | set(self.added))

    def warnings(self) -> list[str]:
        messages = []
        for group, users in sorted(self.missing_groups.items()):
            messages.append(
                f"El grupo {group} se usa (objetos {_short(users)}) pero ningún "
                "objeto del nivel de origen pertenece a él"
            )
        for group, users in sorted(self.not_included.items()):
            messages.append(
                f"Los objetos {_short(users)} apuntan al grupo {group}, pero sus "
                "objetos no se importan (activa «incluir dependencias»)"
            )
        for group, triggers in sorted(self.incoming.items()):
            messages.append(
                f"Los objetos importados del grupo {group} son objetivo de "
                f"triggers que NO se importan (objetos {_short(triggers)})"
            )
        for ref in self.unknown:
            messages.append(
                f"Objeto {ref.object_index}: {ref.key}={ref.value} — {ref.reason}"
            )
        return messages


def _short(values: Sequence[int], limit: int = 8) -> str:
    text = ", ".join(str(v) for v in values[:limit])
    return text + (f" … (+{len(values) - limit})" if len(values) > limit else "")


def resolve_dependencies(
    objects: Sequence[LevelObject],
    selected: Iterable[int],
    include_dependencies: bool = True,
) -> DependencyReport:
    """Calcula qué más necesita la selección.

    - Dependencias salientes: un trigger seleccionado apunta al grupo G →
      los objetos del grupo G son necesarios (se añaden si se pide).
    - Dependencias entrantes: un objeto seleccionado está en el grupo G y un
      trigger NO seleccionado apunta a G → solo se avisa.
    """
    by_index = {obj.index: obj for obj in objects}
    members = groups_defined(objects)
    report = DependencyReport(selected=sorted(set(selected)))

    chosen = set(report.selected)
    pending = list(chosen)
    seen_unknown: set[tuple[int, str]] = set()

    while pending:
        index = pending.pop()
        refs, unknown = references_of(by_index[index])
        for item in unknown:
            if (item.object_index, item.key) not in seen_unknown:
                seen_unknown.add((item.object_index, item.key))
                report.unknown.append(item)
        for ref in refs:
            targets = members.get(ref.group)
            if not targets:
                report.missing_groups.setdefault(ref.group, []).append(index)
                continue
            if not include_dependencies:
                continue
            for target in targets:
                if target not in chosen:
                    chosen.add(target)
                    report.added.append(target)
                    pending.append(target)

    if not include_dependencies:
        # Aun así, informar de lo que falta en la selección.
        for index in report.selected:
            refs, _ = references_of(by_index[index])
            for ref in refs:
                outside = [t for t in members.get(ref.group, []) if t not in chosen]
                if outside:
                    report.not_included.setdefault(ref.group, []).append(index)

    final_groups = {g for i in chosen for g in by_index[i].groups}
    for obj in objects:
        if obj.index in chosen:
            continue
        refs, _ = references_of(obj)
        for ref in refs:
            if ref.group in final_groups:
                report.incoming.setdefault(ref.group, []).append(obj.index)

    report.added.sort()
    for table in (report.missing_groups, report.not_included, report.incoming):
        for group, users in table.items():
            table[group] = sorted(set(users))
    return report


# --------------------------------------------------------------------------
# Conflictos y remapeo
# --------------------------------------------------------------------------

def find_conflicts(
    imported: Iterable[LevelObject],
    target: Iterable[LevelObject],
) -> set[int]:
    return groups_used(imported) & groups_used(target)


def plan_remap(
    conflicts: Iterable[int],
    reserved: Iterable[int],
    max_group: int = MAX_GROUP_ID_22,
) -> dict[int, int]:
    """Asigna a cada grupo en conflicto el menor grupo libre."""
    taken = set(reserved)
    mapping: dict[int, int] = {}
    candidate = 1
    for group in sorted(set(conflicts)):
        while candidate in taken:
            candidate += 1
        if candidate > max_group:
            raise ValueError(
                f"No quedan grupos libres por debajo de {max_group} "
                f"para remapear el grupo {group}"
            )
        mapping[group] = candidate
        taken.add(candidate)
    return mapping


def apply_remap(
    objects: Iterable[LevelObject],
    mapping: dict[int, int],
) -> list[LevelObject]:
    """Copias con los grupos remapeados en 57 y en las referencias 51/71."""
    result = []
    for obj in objects:
        new = obj.copy()
        if mapping:
            groups = obj.groups
            if any(g in mapping for g in groups):
                new.set(KEY_GROUPS, format_group_list(mapping.get(g, g) for g in groups))
            refs, _ = references_of(obj)
            for ref in refs:
                if ref.group in mapping:
                    new.set(ref.key, str(mapping[ref.group]))
        result.append(new)
    return result


__all__ = [
    "DependencyReport",
    "GroupReference",
    "UnknownReference",
    "apply_remap",
    "default_max_group",
    "find_conflicts",
    "groups_defined",
    "groups_used",
    "parse_group_list",
    "plan_remap",
    "references_of",
    "resolve_dependencies",
]
