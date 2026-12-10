"""Importación de objetos y triggers de un nivel a otro.

Flujo: seleccionar → resolver dependencias → detectar conflictos →
(opcional) remapear grupos → desplazar → añadir al nivel de destino.

Los objetos se copian con su texto original: solo cambian las claves que el
usuario pide cambiar (posición 2/3 y, si activa el remapeo, 57/51/71).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .gd_keys import is_trigger
from .group_refs import (
    DependencyReport,
    apply_remap,
    default_max_group,
    find_conflicts,
    groups_used,
    plan_remap,
    resolve_dependencies,
)
from .link_ids import apply_link_remap, links_used, partial_links, plan_link_remap
from .level_objects import (
    LevelObject,
    bounding_box,
    offset_objects,
    parse_objects,
    serialize_objects,
)
from .save_file import LevelEntry


# --------------------------------------------------------------------------
# Selección
# --------------------------------------------------------------------------

def select_all(objects: Sequence[LevelObject]) -> list[int]:
    return [obj.index for obj in objects]


def select_triggers(objects: Sequence[LevelObject]) -> list[int]:
    """Triggers según la lista de IDs conocidos (hipótesis, ver gd_keys)."""
    return [obj.index for obj in objects if is_trigger(obj.object_id)]


def select_by_group(objects: Sequence[LevelObject], group: int) -> list[int]:
    return [obj.index for obj in objects if group in obj.groups]


def select_by_object_id(objects: Sequence[LevelObject], object_id: str) -> list[int]:
    return [obj.index for obj in objects if obj.object_id == object_id]


# --------------------------------------------------------------------------
# Plan
# --------------------------------------------------------------------------

POSITION_KEEP = "keep"          # mismas coordenadas que en el origen
POSITION_OFFSET = "offset"      # desplazar dx, dy
POSITION_AT = "at"              # esquina inferior izquierda en (x, y)
POSITION_AFTER_LAST = "after"   # a la derecha del último objeto del destino


@dataclass
class ImportOptions:
    include_dependencies: bool = True
    remap_groups: bool = False          # usa claves en hipótesis: opt-in
    # Renumerar enlaces (108) que coincidan con el destino. Activado por
    # defecto: GD trata 108 como identificador por nivel (ver link_ids).
    remap_links: bool = True
    position_mode: str = POSITION_KEEP
    x: float = 0.0
    y: float = 0.0
    margin: float = 90.0                # separación para POSITION_AFTER_LAST
    max_group: int | None = None


@dataclass
class ImportPlan:
    source_objects: list[LevelObject]
    target_objects: list[LevelObject]
    dependencies: DependencyReport
    conflicts: set[int]
    remap: dict[int, int]
    link_remap: dict[int, int]
    dx: float
    dy: float
    objects_to_add: list[LevelObject]
    warnings: list[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.objects_to_add)

    @property
    def trigger_count(self) -> int:
        return sum(1 for obj in self.objects_to_add if is_trigger(obj.object_id))

    def summary(self) -> list[str]:
        lines = [
            f"Objetos seleccionados: {len(self.dependencies.selected)}",
            f"Añadidos por dependencias: {len(self.dependencies.added)}",
            f"Total a importar: {self.count} (triggers: {self.trigger_count})",
            f"Objetos actuales en el destino: {len(self.target_objects)}",
            f"Desplazamiento: dx={self.dx:g}, dy={self.dy:g}",
        ]
        if self.conflicts:
            lines.append(
                "Grupos en conflicto con el destino: "
                + ", ".join(str(g) for g in sorted(self.conflicts))
            )
        if self.link_remap:
            lines.append(
                "Enlaces (108) renumerados: "
                + ", ".join(f"{a}→{b}" for a, b in sorted(self.link_remap.items()))
            )
        if self.remap:
            lines.append(
                "Remapeo: "
                + ", ".join(f"{a}→{b}" for a, b in sorted(self.remap.items()))
            )
        return lines


def _compute_offset(
    selected: Sequence[LevelObject],
    target: Sequence[LevelObject],
    options: ImportOptions,
) -> tuple[float, float]:
    if options.position_mode == POSITION_KEEP:
        return 0.0, 0.0
    if options.position_mode == POSITION_OFFSET:
        return options.x, options.y
    box = bounding_box(selected)
    if box is None:
        return 0.0, 0.0
    min_x, min_y, _, _ = box
    if options.position_mode == POSITION_AT:
        return options.x - min_x, options.y - min_y
    if options.position_mode == POSITION_AFTER_LAST:
        target_box = bounding_box(target)
        start = (target_box[2] if target_box else 0.0) + options.margin
        return start - min_x, 0.0
    raise ValueError(f"Modo de posición desconocido: {options.position_mode}")


def _item_ids(objects: Iterable[LevelObject]) -> set[int]:
    values = set()
    for obj in objects:
        value = obj.get("80")
        if value is not None and value.strip().isdigit() and int(value) > 0:
            values.add(int(value))
    return values


def build_plan(
    source_objects: Sequence[LevelObject],
    selected: Iterable[int],
    target_objects: Sequence[LevelObject],
    options: ImportOptions | None = None,
    game_version: str | None = None,
) -> ImportPlan:
    options = options or ImportOptions()
    selected = list(selected)
    if not selected:
        raise ValueError("No hay objetos seleccionados")

    report = resolve_dependencies(
        source_objects, selected, include_dependencies=options.include_dependencies
    )
    by_index = {obj.index: obj for obj in source_objects}
    chosen = [by_index[i] for i in report.final]

    warnings = report.warnings()
    conflicts = find_conflicts(chosen, target_objects)
    remap: dict[int, int] = {}

    if conflicts and options.remap_groups:
        max_group = options.max_group or default_max_group(game_version)
        reserved = groups_used(target_objects) | groups_used(chosen)
        remap = plan_remap(conflicts, reserved, max_group=max_group)
        warnings.append(
            "Remapeo de grupos activado: usa las claves 57/51/71, cuyo "
            "significado aún no se ha verificado en el juego"
        )
    elif conflicts:
        warnings.append(
            "Hay grupos en conflicto con el destino: los objetos importados "
            "compartirán esos grupos con los existentes (remapeo desactivado)"
        )

    shared_items = _item_ids(chosen) & _item_ids(target_objects)
    if shared_items:
        warnings.append(
            "Item IDs (80) que ya usa el destino: "
            + ", ".join(str(i) for i in sorted(shared_items)[:10])
            + (" …" if len(shared_items) > 10 else "")
            + " (no se renumeran: significado de 80 sin verificar)"
        )

    remapped = apply_remap(chosen, remap)

    link_remap: dict[int, int] = {}
    if options.remap_links:
        link_remap = plan_link_remap(remapped, target_objects)
        remapped = apply_link_remap(remapped, link_remap)
    elif links_used(remapped) & links_used(target_objects):
        warnings.append(
            "Enlaces (108) en conflicto con el destino: los objetos importados "
            "quedarán enlazados con objetos existentes (renumeración desactivada)"
        )
    for link, outside in sorted(partial_links(source_objects, report.final).items()):
        warnings.append(
            f"El enlace 108={link} tiene {outside} objeto(s) en el origen que no se importan"
        )

    dx, dy = _compute_offset(remapped, target_objects, options)
    moved = offset_objects(remapped, dx, dy)

    return ImportPlan(
        source_objects=list(source_objects),
        target_objects=list(target_objects),
        dependencies=report,
        conflicts=conflicts,
        remap=remap,
        link_remap=link_remap,
        dx=dx,
        dy=dy,
        objects_to_add=moved,
        warnings=warnings,
    )


def apply_plan(target: LevelEntry, plan: ImportPlan) -> int:
    """Añade los objetos del plan al final del nivel. Devuelve el total."""
    content = target.content()
    existing = content.objects
    if len(existing) != len(plan.target_objects):
        raise ValueError(
            "El nivel de destino ha cambiado desde que se preparó el plan"
        )
    new_objects = existing + serialize_objects(plan.objects_to_add)
    target.set_content(content.replace_objects(new_objects))
    return len(new_objects)


def level_objects(entry: LevelEntry) -> list[LevelObject]:
    return parse_objects(entry.content())
