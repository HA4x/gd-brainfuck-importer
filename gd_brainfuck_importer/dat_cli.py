"""Línea de comandos para guardados de GD (CCLocalLevels.dat).

    python -m gd_brainfuck_importer.dat_cli info GUARDADO
    python -m gd_brainfuck_importer.dat_cli level GUARDADO --slot k_0
    python -m gd_brainfuck_importer.dat_cli check ARCHIVO
    python -m gd_brainfuck_importer.dat_cli import-levels --target T --source S --slots k_0,k_2 --output OUT
    python -m gd_brainfuck_importer.dat_cli import-objects --target T --target-slot k_0 --source S --source-slot k_1 --output OUT
    python -m gd_brainfuck_importer.dat_cli import-bf --target T --target-slot k_0 --json PROGRAMA.json --output OUT
    python -m gd_brainfuck_importer.dat_cli backup GUARDADO [--dir backups]
    python -m gd_brainfuck_importer.dat_cli restore COPIA --to GUARDADO [--dir backups]
    python -m gd_brainfuck_importer.dat_cli replace-original --copy C --original O --expected-sha SHA --confirm

Ninguna orden escribe sobre el guardado de entrada: las importaciones
generan un archivo nuevo (--output) validado.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from .gd_keys import object_label
from .json_loader import InputFormatError
from .level_merger import DUPLICATE_POLICIES, ON_DUPLICATE_SKIP, find_duplicates
from .level_objects import parse_objects
from .object_importer import (
    POSITION_AFTER_LAST,
    POSITION_AT,
    POSITION_KEEP,
    POSITION_OFFSET,
    ImportOptions,
    level_objects,
    select_all,
    select_by_group,
    select_by_object_id,
    select_triggers,
)
from .safe_io import BackupInfo, ValidationError, list_backups, sha256_file
from .save_file import SaveFile
from .save_format import UnsupportedSaveFormat
from .workspace import (
    BRAINFUCK_CONVERTER_NOTE,
    Workspace,
    brainfuck_conversion,
    load_brainfuck_document,
)

DEFAULT_BACKUP_DIR = Path("backups")
POSITION_MODES = (POSITION_KEEP, POSITION_OFFSET, POSITION_AT, POSITION_AFTER_LAST)


def _print_levels(save: SaveFile) -> None:
    for entry in save.levels():
        if entry.has_data:
            try:
                count = str(len(entry.content().objects))
            except Exception as exc:  # noqa: BLE001
                count = f"error: {exc}"
        else:
            count = "sin k4"
        print(f"  {entry.slot:>6}  {entry.name!r:<32} autor={entry.author!r:<16} objetos={count}")


def cmd_info(args) -> int:
    save = SaveFile.load(args.save)
    print(f"Archivo: {args.save}")
    print(f"SHA-256: {save.source_sha256}")
    print(f"Formato: {save.format.describe()}")
    for note in save.format.notes:
        print(f"  nota: {note}")
    print(f"Versión del guardado (LLM_02): {save.game_version}")
    print(f"Niveles: {len(save.levels())}")
    _print_levels(save)
    return 0


def cmd_level(args) -> int:
    save = SaveFile.load(args.save)
    entry = save.level(args.slot)
    print(f"{entry.slot}: {entry.name}")
    for key, tag, value in entry.metadata():
        shown = value if len(value) <= 70 else value[:67] + "…"
        print(f"  {key:<6} <{tag}> {shown}")
    if entry.description:
        print(f"  descripción: {entry.description}")
    if not entry.has_data:
        print("  (sin k4: nunca se guardó desde el editor)")
        return 0
    objects = parse_objects(entry.content())
    kinds = Counter(object_label(o.object_id) for o in objects)
    print(f"  objetos: {len(objects)}")
    for label, count in kinds.most_common(args.top):
        print(f"    {count:>7}  {label}")
    return 0


def cmd_check(args) -> int:
    save = SaveFile.load(args.file)
    problems = 0
    for entry in save.levels():
        if not entry.has_data:
            continue
        try:
            entry.content()
        except Exception as exc:  # noqa: BLE001
            problems += 1
            print(f"  {entry.slot} «{entry.name}»: k4 ilegible ({exc})")
    slots = [e.slot for e in save.levels()]
    if slots != [f"k_{i}" for i in range(len(slots))]:
        problems += 1
        print("  los slots no son consecutivos desde k_0")
    print(f"Formato: {save.format.describe()}")
    print(f"Niveles: {len(slots)} · problemas: {problems}")
    return 0 if problems == 0 and save.format.native else 1


def _finish(ws: Workspace, output: Path) -> int:
    result = ws.save_copy(output)
    print(f"Archivo generado y validado: {result.path}")
    print(f"SHA-256: {result.sha256}")
    print(f"Original intacto: {ws.path} (SHA-256 {ws.original_sha256})")
    return 0


def cmd_import_levels(args) -> int:
    ws = Workspace.open(args.target)
    source = SaveFile.load(args.source)
    slots = [s.strip() for s in args.slots.split(",")] if args.slots else [e.slot for e in source.levels()]
    entries = [source.level(s) for s in slots]
    for dup in find_duplicates(entries, ws.save):
        same = " (mismo contenido)" if dup.same_content else ""
        print(f"Duplicado: «{dup.name}» ya existe en {', '.join(dup.target_slots)}{same}")
    result = ws.import_levels(source, slots, args.on_duplicate)
    for line in result.summary():
        print(line)
    return _finish(ws, args.output)


def _selection(objects, spec: str) -> list[int]:
    if spec == "all":
        return select_all(objects)
    if spec == "triggers":
        return select_triggers(objects)
    kind, _, value = spec.partition(":")
    if kind == "group":
        return select_by_group(objects, int(value))
    if kind == "id":
        return select_by_object_id(objects, value)
    if kind == "indices":
        wanted = {int(v) for v in value.split(",") if v.strip()}
        return [o.index for o in objects if o.index in wanted]
    raise ValueError(f"Selección no válida: {spec}")


def _options(args) -> ImportOptions:
    return ImportOptions(
        include_dependencies=not args.no_deps,
        remap_groups=args.remap_groups,
        remap_links=not args.no_remap_links,
        position_mode=args.position,
        x=args.x,
        y=args.y,
    )


def _apply(ws: Workspace, objects, selected, args) -> int:
    plan = ws.plan_objects(objects, selected, args.target_slot, _options(args))
    for line in plan.summary():
        print(line)
    for warning in plan.warnings:
        print(f"Aviso: {warning}")
    if args.dry_run:
        print("Simulación: no se ha generado ningún archivo")
        return 0
    ws.apply_objects(plan, args.target_slot)
    return _finish(ws, args.output)


def cmd_import_objects(args) -> int:
    ws = Workspace.open(args.target)
    source = ws.save if args.source is None else SaveFile.load(args.source)
    objects = level_objects(source.level(args.source_slot))
    selected = _selection(objects, args.select)
    print(f"Objetos en el origen: {len(objects)} · seleccionados: {len(selected)}")
    return _apply(ws, objects, selected, args)


def cmd_import_bf(args) -> int:
    document = load_brainfuck_document(args.json)
    conversion = brainfuck_conversion(document, spacing=args.spacing, counters=not args.no_counters)
    objects = conversion.objects
    print(f"Triggers del programa: {len(document['triggers'])} · objetos generados: {len(objects)}")
    for note in conversion.notes:
        print(f"  {note}")
    print(f"Nota: {BRAINFUCK_CONVERTER_NOTE}")
    ws = Workspace.open(args.target)
    return _apply(ws, objects, [o.index for o in objects], args)


def cmd_backup(args) -> int:
    ws = Workspace.open(args.save)
    info = ws.backup(args.dir)
    print(f"Copia: {info.path}\nSHA-256: {info.sha256}")
    return 0


def cmd_restore(args) -> int:
    backup = next((b for b in list_backups(args.dir) if b.path.resolve() == Path(args.backup).resolve()), None)
    if backup is None:
        backup = BackupInfo(path=Path(args.backup), original=Path(args.to),
                            sha256=sha256_file(args.backup), created="")
    ws = Workspace.open(args.to)
    previous = ws.restore(backup, args.dir)
    print(f"Restaurado {backup.path} → {args.to}")
    if previous:
        print(f"El archivo anterior se guardó en {previous.path}")
    return 0


def cmd_replace_original(args) -> int:
    ws = Workspace.open(args.original)
    if ws.original_sha256 != args.expected_sha:
        print("El original no coincide con el SHA-256 indicado: no se sustituye")
        return 1
    backup = ws.replace_original(args.copy, args.dir, confirmed=args.confirm)
    print(f"Original sustituido. Copia de seguridad: {backup.path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Herramientas para CCLocalLevels.dat")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("info", help="formato y lista de niveles")
    p.add_argument("save", type=Path)
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("level", help="metadatos y objetos de un nivel")
    p.add_argument("save", type=Path)
    p.add_argument("--slot", required=True)
    p.add_argument("--top", type=int, default=15)
    p.set_defaults(func=cmd_level)

    p = sub.add_parser("check", help="comprueba que un archivo se lee entero")
    p.add_argument("file", type=Path)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("import-levels", help="importa niveles completos")
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--slots", help="slots de origen separados por comas (por defecto, todos)")
    p.add_argument("--on-duplicate", choices=DUPLICATE_POLICIES, default=ON_DUPLICATE_SKIP)
    p.add_argument("--output", type=Path, required=True)
    p.set_defaults(func=cmd_import_levels)

    def object_args(p):
        p.add_argument("--target", type=Path, required=True)
        p.add_argument("--target-slot", required=True)
        p.add_argument("--no-deps", action="store_true", help="no incluir dependencias")
        p.add_argument("--remap-groups", action="store_true",
                       help="remapear grupos en conflicto (claves no verificadas)")
        p.add_argument("--no-remap-links", action="store_true",
                       help="no renumerar enlaces (108) que coincidan con el destino")
        p.add_argument("--position", choices=POSITION_MODES, default=POSITION_KEEP)
        p.add_argument("--x", type=float, default=0.0)
        p.add_argument("--y", type=float, default=0.0)
        p.add_argument("--dry-run", action="store_true", help="solo mostrar el plan")
        p.add_argument("--output", type=Path)

    p = sub.add_parser("import-objects", help="importa objetos/triggers de otro nivel")
    p.add_argument("--source", type=Path, help="guardado de origen (por defecto, el de destino)")
    p.add_argument("--source-slot", required=True)
    p.add_argument("--select", default="all",
                   help="all | triggers | group:N | id:N | indices:0,1,2")
    object_args(p)
    p.set_defaults(func=cmd_import_objects)

    p = sub.add_parser("import-bf", help="importa un programa gd-brainfuck (JSON)")
    p.add_argument("--json", type=Path, required=True)
    p.add_argument("--columns", type=int, default=10, help="sin efecto (se mantiene por compatibilidad)")
    p.add_argument("--spacing", type=int, default=30, help="separación en X entre triggers")
    p.add_argument("--no-counters", action="store_true",
                   help="no añadir contadores (Item Display) de las variables")
    object_args(p)
    p.set_defaults(func=cmd_import_bf, no_deps=True)

    p = sub.add_parser("backup", help="copia de seguridad verificada")
    p.add_argument("save", type=Path)
    p.add_argument("--dir", type=Path, default=DEFAULT_BACKUP_DIR)
    p.set_defaults(func=cmd_backup)

    p = sub.add_parser("restore", help="restaura una copia de seguridad")
    p.add_argument("backup", type=Path)
    p.add_argument("--to", type=Path, required=True)
    p.add_argument("--dir", type=Path, default=DEFAULT_BACKUP_DIR)
    p.set_defaults(func=cmd_restore)

    p = sub.add_parser("replace-original", help="sustituye el original por una copia validada")
    p.add_argument("--copy", type=Path, required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--expected-sha", required=True,
                   help="SHA-256 que tenía el original al generar la copia")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--dir", type=Path, default=DEFAULT_BACKUP_DIR)
    p.set_defaults(func=cmd_replace_original)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    needs_output = args.command in ("import-levels", "import-objects", "import-bf")
    if needs_output and not getattr(args, "dry_run", False) and args.output is None:
        parser.error("falta --output (archivo nuevo donde guardar el resultado)")
    try:
        return args.func(args)
    except (FileNotFoundError, UnsupportedSaveFormat, ValidationError,
            InputFormatError, KeyError, ValueError, OSError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
