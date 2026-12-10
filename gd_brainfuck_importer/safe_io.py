"""Escritura segura: copias de seguridad, validación y sustitución explícita.

Reglas:
- Nunca se escribe sobre el archivo de origen al generar un guardado.
- Todo se escribe primero en un archivo temporal, se vuelve a leer y se
  valida; solo entonces se mueve a su destino (os.replace, atómico).
- Si una validación falla, se borra el temporal y el destino no cambia.
- Sustituir el guardado original exige confirmación explícita, que el
  original no haya cambiado desde que se cargó y una copia de seguridad previa.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

from .save_file import LevelSnapshot, SaveFile
from .save_format import COMPRESSION_GZIP, CONTAINER_XOR_BASE64, GD_XML_DECLARATION

MANIFEST_SUFFIX = ".json"


class ValidationError(ValueError):
    """El archivo generado no supera las validaciones."""


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _same_file(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve() or (b.exists() and os.path.samefile(a, b))
    except OSError:
        return False


# --------------------------------------------------------------------------
# Copias de seguridad
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class BackupInfo:
    path: Path
    original: Path
    sha256: str
    created: str

    @property
    def manifest(self) -> Path:
        return self.path.with_name(self.path.name + MANIFEST_SUFFIX)


def create_backup(path: str | Path, backup_dir: str | Path) -> BackupInfo:
    """Copia ``path`` a ``backup_dir`` con fecha y SHA-256, y la verifica."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    folder = Path(backup_dir)
    folder.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = folder / f"{source.stem}.{stamp}{source.suffix}"
    expected = sha256_file(source)

    shutil.copy2(source, target)
    if sha256_file(target) != expected:
        target.unlink(missing_ok=True)
        raise ValidationError("La copia de seguridad no coincide con el original")

    info = BackupInfo(
        path=target,
        original=source.resolve(),
        sha256=expected,
        created=datetime.now().isoformat(timespec="seconds"),
    )
    info.manifest.write_text(json.dumps({
        "original": str(info.original),
        "sha256": info.sha256,
        "created": info.created,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    return info


def list_backups(backup_dir: str | Path) -> list[BackupInfo]:
    folder = Path(backup_dir)
    if not folder.is_dir():
        return []
    result = []
    for manifest in sorted(folder.glob("*" + MANIFEST_SUFFIX), reverse=True):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        backup = manifest.with_name(manifest.name[: -len(MANIFEST_SUFFIX)])
        if backup.is_file():
            result.append(BackupInfo(
                path=backup,
                original=Path(data.get("original", "")),
                sha256=str(data.get("sha256", "")),
                created=str(data.get("created", "")),
            ))
    return result


def restore_backup(
    backup: BackupInfo,
    destination: str | Path,
    backup_dir: str | Path,
) -> BackupInfo | None:
    """Restaura una copia. Antes guarda el archivo actual como otra copia.

    Devuelve la copia de seguridad del archivo que había (o None si no había).
    """
    destination = Path(destination)
    if sha256_file(backup.path) != backup.sha256:
        raise ValidationError("La copia de seguridad está dañada (SHA-256 distinto)")
    SaveFile.load(backup.path)  # debe poder leerse

    previous = create_backup(destination, backup_dir) if destination.exists() else None
    _atomic_copy(backup.path, destination)
    if sha256_file(destination) != backup.sha256:
        raise ValidationError("La restauración no coincide con la copia")
    return previous


def _atomic_copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".tmp-", dir=destination.parent)
    os.close(fd)
    try:
        shutil.copyfile(source, temp)
        os.replace(temp, destination)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


# --------------------------------------------------------------------------
# Validación
# --------------------------------------------------------------------------

@dataclass
class Expectation:
    """Lo que debe contener el archivo generado."""

    levels: list[LevelSnapshot]
    object_counts: dict[str, int] = field(default_factory=dict)
    must_keep: list[LevelSnapshot] = field(default_factory=list)


def expectation_for(
    modified: SaveFile,
    original: Iterable[LevelSnapshot] = (),
    object_counts: dict[str, int] | None = None,
) -> Expectation:
    """Expectativa: el estado en memoria + niveles originales que deben seguir."""
    return Expectation(
        levels=modified.snapshot(),
        object_counts=dict(object_counts or {}),
        must_keep=list(original),
    )


def validate_save_file(path: str | Path, expected: Expectation) -> list[str]:
    """Relee ``path`` y lo compara con lo esperado. Devuelve los errores."""
    errors: list[str] = []
    raw = Path(path).read_bytes()
    try:
        save = SaveFile.from_bytes(raw)
    except Exception as exc:  # noqa: BLE001 — cualquier fallo invalida
        return [f"No se puede volver a leer: {exc}"]

    fmt = save.format
    if fmt.container != CONTAINER_XOR_BASE64 or fmt.compression != COMPRESSION_GZIP:
        errors.append(f"Formato inesperado: {fmt.describe()}")
    if fmt.xml_declaration != GD_XML_DECLARATION:
        errors.append(f"Cabecera XML inesperada: {fmt.xml_declaration!r}")

    written = save.snapshot()
    if [s.slot for s in written] != [f"k_{i}" for i in range(len(written))]:
        errors.append("Los slots k_N no son consecutivos desde k_0")
    if written != expected.levels:
        errors.append(_describe_level_mismatch(expected.levels, written))

    present = {(s.name, s.element_sha256) for s in written}
    for keep in expected.must_keep:
        if (keep.name, keep.element_sha256) not in present:
            errors.append(f"Falta o ha cambiado el nivel original «{keep.name}»")

    for slot, count in expected.object_counts.items():
        try:
            actual = len(save.level(slot).content().objects)
        except (KeyError, ValueError) as exc:
            errors.append(f"{slot}: no se pueden contar los objetos ({exc})")
            continue
        if actual != count:
            errors.append(f"{slot}: {actual} objetos, se esperaban {count}")

    return errors


def _describe_level_mismatch(expected, written) -> str:
    if len(expected) != len(written):
        return f"Número de niveles: {len(written)}, se esperaban {len(expected)}"
    for a, b in zip(expected, written):
        if a != b:
            return f"El nivel {a.slot} («{a.name}») no coincide con lo esperado"
    return "Los niveles no coinciden con lo esperado"


# --------------------------------------------------------------------------
# Escritura
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class WriteResult:
    path: Path
    sha256: str
    levels: int


def write_save(
    save: SaveFile,
    output: str | Path,
    expected: Expectation,
    protected: Iterable[str | Path] = (),
) -> WriteResult:
    """Escribe ``save`` en ``output`` solo si la copia temporal es válida.

    ``protected``: archivos que no se pueden sobrescribir (el original, etc.).
    El origen del guardado siempre está protegido.
    """
    output = Path(output)
    guarded = [Path(p) for p in protected]
    if save.source_path is not None:
        guarded.append(save.source_path)
    for path in guarded:
        if _same_file(path, output):
            raise ValueError(
                f"No se puede escribir sobre {path}: usa «sustituir original»"
            )

    protected_hashes = {p: sha256_file(p) for p in guarded if p.is_file()}

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".tmp-", suffix=".dat", dir=output.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(save.to_bytes())
        errors = validate_save_file(temp, expected)
        if errors:
            raise ValidationError("; ".join(errors))
        digest = sha256_file(temp)
        os.replace(temp, output)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise

    for path, digest_before in protected_hashes.items():
        if sha256_file(path) != digest_before:
            raise ValidationError(f"¡El archivo protegido {path} ha cambiado!")
    if sha256_file(output) != digest:
        raise ValidationError("El archivo final no coincide con el validado")

    return WriteResult(path=output, sha256=digest, levels=len(expected.levels))


def replace_original(
    validated_copy: str | Path,
    original: str | Path,
    expected_original_sha256: str,
    backup_dir: str | Path,
    confirmed: bool,
) -> BackupInfo:
    """Sustituye el guardado original por una copia ya validada.

    Requiere ``confirmed=True``. Falla si el original ha cambiado desde que se
    cargó (por ejemplo, porque GD lo ha vuelto a guardar).
    """
    if not confirmed:
        raise ValueError("La sustitución del original requiere confirmación explícita")
    validated_copy = Path(validated_copy)
    original = Path(original)

    if _same_file(validated_copy, original):
        raise ValueError("La copia y el original son el mismo archivo")
    if sha256_file(original) != expected_original_sha256:
        raise ValidationError(
            "El original ha cambiado desde que se cargó (¿GD está abierto o "
            "ha guardado?). Vuelve a cargarlo y repite la importación."
        )
    SaveFile.load(validated_copy)  # debe poder leerse

    backup = create_backup(original, backup_dir)
    copy_sha = sha256_file(validated_copy)
    _atomic_copy(validated_copy, original)
    if sha256_file(original) != copy_sha:
        # Restaurar inmediatamente la copia de seguridad.
        _atomic_copy(backup.path, original)
        raise ValidationError("La sustitución no se verificó; se ha restaurado el original")
    return backup
