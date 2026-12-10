"""Sesión de trabajo sobre un guardado de destino (lógica común GUI/CLI).

El guardado de destino se carga en memoria. Todas las importaciones se
aplican en memoria y solo se escriben con ``save_copy`` (archivo nuevo,
validado) o con ``replace_original`` (confirmación explícita).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .converter import convert_triggers
from .json_loader import InputFormatError, load_document
from .level_merger import LevelImportResult, import_levels
from .level_objects import LevelObject
from .object_importer import ImportOptions, ImportPlan, apply_plan, build_plan, level_objects
from .safe_io import (
    BackupInfo,
    WriteResult,
    create_backup,
    expectation_for,
    replace_original,
    restore_backup,
    write_save,
)
from .save_file import LevelEntry, LevelSnapshot, SaveFile

BRAINFUCK_FORMAT = "gd-brainfuck-triggers"


def load_brainfuck_document(source: str | Path | None = None, text: str | None = None) -> dict[str, Any]:
    """Carga y valida un JSON de gd-brainfuck-web (archivo o texto)."""
    if text is not None:
        try:
            document = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputFormatError(f"JSON inválido: {exc}") from exc
        if not isinstance(document, dict):
            raise InputFormatError("La raíz del JSON debe ser un objeto")
        for key in ("items", "groups", "triggers"):
            if not isinstance(document.get(key), list):
                raise InputFormatError(f"El campo '{key}' debe ser una lista")
    else:
        document = load_document(source)
    if document.get("format") != BRAINFUCK_FORMAT:
        raise InputFormatError(
            f"Formato no compatible: se esperaba «{BRAINFUCK_FORMAT}»"
        )
    return document


def brainfuck_objects(document: dict[str, Any], columns: int = 10, spacing: int = 30) -> list[LevelObject]:
    """Convierte los triggers con el conversor existente (sin modificarlo)."""
    converted = convert_triggers(document["triggers"], columns=columns, spacing=spacing)
    objects = []
    for index, properties in enumerate(converted):
        obj = LevelObject.from_mapping(properties)
        obj.index = index
        objects.append(obj)
    return objects


BRAINFUCK_PENDING_WARNING = (
    "El conversor actual NO genera un programa funcional en GD 2.1: no asigna "
    "el grupo propio (57) ni Spawn Triggered (62) a los triggers, pone en 51 el "
    "valor de comparación de los Count, ignora override y los modos, y no crea "
    "el Spawn de entrada (reports/fase5-propuesta-conversor.md)."
)


@dataclass
class Workspace:
    save: SaveFile
    path: Path
    original_sha256: str
    original_levels: list[LevelSnapshot]
    log: list[str] = field(default_factory=list)
    _touched: set[int] = field(default_factory=set)
    _object_counts: dict[int, int] = field(default_factory=dict)
    # id(elemento) → (elemento, instantánea). Se guarda el elemento para que
    # su id() no se reutilice mientras dure la sesión.
    _original_ids: dict[int, tuple[Any, LevelSnapshot]] = field(default_factory=dict)
    listeners: list[Callable[[str], None]] = field(default_factory=list)

    # -- apertura --------------------------------------------------------------
    @classmethod
    def open(cls, path: str | Path) -> "Workspace":
        path = Path(path)
        save = SaveFile.load(path)
        levels = save.levels()
        workspace = cls(
            save=save,
            path=path,
            original_sha256=save.source_sha256 or "",
            original_levels=[entry.snapshot() for entry in levels],
        )
        workspace._original_ids = {
            id(entry.element): (entry.element, snap)
            for entry, snap in zip(levels, workspace.original_levels)
        }
        workspace.record(
            f"Abierto {path} · {len(levels)} niveles · {save.format.describe()} · "
            f"SHA-256 {workspace.original_sha256[:16]}…"
        )
        return workspace

    def record(self, message: str) -> None:
        line = f"[{datetime.now():%H:%M:%S}] {message}"
        self.log.append(line)
        for listener in self.listeners:
            listener(line)

    @property
    def modified(self) -> bool:
        return bool(self._touched) or len(self.save.levels()) != len(self.original_levels)

    def _touch(self, entry: LevelEntry) -> None:
        self._touched.add(id(entry.element))

    # -- niveles -------------------------------------------------------------------
    def import_levels(
        self,
        source: SaveFile,
        slots: list[str],
        policy: str,
        policies: dict[str, str] | None = None,
    ) -> LevelImportResult:
        entries = [source.level(slot) for slot in slots]
        # Los niveles que se van a reemplazar dejan de ser «intactos».
        for entry in entries:
            for match in self.save.find_by_name(entry.name):
                if (policies or {}).get(entry.slot, policy) == "reemplazar":
                    self._touch(match)
        result = import_levels(entries, self.save, policy, policies)
        for line in result.summary():
            self.record(line)
        return result

    # -- objetos --------------------------------------------------------------------
    def plan_objects(
        self,
        source_objects: list[LevelObject],
        selected: list[int],
        target_slot: str,
        options: ImportOptions,
    ) -> ImportPlan:
        target = self.save.level(target_slot)
        return build_plan(
            source_objects,
            selected,
            level_objects(target),
            options,
            game_version=self.save.game_version,
        )

    def apply_objects(self, plan: ImportPlan, target_slot: str) -> int:
        target = self.save.level(target_slot)
        total = apply_plan(target, plan)
        self._touch(target)
        self._object_counts[id(target.element)] = total
        self.record(
            f"Importados {plan.count} objetos en «{target.name}» ({target_slot}); "
            f"ahora tiene {total}"
        )
        for warning in plan.warnings:
            self.record(f"  aviso: {warning}")
        return total

    # -- escritura --------------------------------------------------------------
    def _expectation(self):
        # Todo nivel original que no se haya modificado ni reemplazado a
        # propósito debe seguir en el archivo, idéntico.
        must_keep = [
            snap for element_id, (_, snap) in self._original_ids.items()
            if element_id not in self._touched
        ]
        counts = {
            entry.slot: self._object_counts[id(entry.element)]
            for entry in self.save.levels()
            if id(entry.element) in self._object_counts
        }
        return expectation_for(self.save, must_keep, counts)

    def save_copy(self, output: str | Path) -> WriteResult:
        result = write_save(self.save, output, self._expectation(), protected=[self.path])
        self.record(
            f"Guardado y validado: {result.path} · SHA-256 {result.sha256[:16]}… · "
            f"original intacto"
        )
        return result

    def replace_original(self, validated_copy: str | Path, backup_dir: str | Path, confirmed: bool) -> BackupInfo:
        backup = replace_original(
            validated_copy, self.path, self.original_sha256, backup_dir, confirmed
        )
        self.record(f"Original sustituido. Copia de seguridad: {backup.path}")
        return backup

    def backup(self, backup_dir: str | Path) -> BackupInfo:
        info = create_backup(self.path, backup_dir)
        self.record(f"Copia de seguridad: {info.path} · SHA-256 {info.sha256[:16]}…")
        return info

    def restore(self, backup: BackupInfo, backup_dir: str | Path) -> BackupInfo | None:
        previous = restore_backup(backup, self.path, backup_dir)
        self.record(f"Restaurada {backup.path} en {self.path}")
        return previous
