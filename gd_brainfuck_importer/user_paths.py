"""Rutas del usuario: guardado de GD, carpeta de la aplicación y ajustes.

Nada de aquí escribe en el guardado de Geometry Dash: solo lo busca. La carpeta
de la aplicación guarda las copias de seguridad, las copias validadas y los
ajustes de la interfaz (modo sencillo o avanzado).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

# Para los tests (o para quien quiera otra carpeta).
APP_DIR_ENV = "GD_BF_IMPORTER_HOME"
GD_STEAM_APPID = "322170"
SAVE_NAME = "CCLocalLevels.dat"


def data_dir() -> Path:
    override = os.environ.get(APP_DIR_ENV)
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "GD Brainfuck Importer"
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "gd-brainfuck-importer"


def backup_dir() -> Path:
    return data_dir() / "copias de seguridad"


def validated_dir() -> Path:
    return data_dir() / "guardados validados"


def settings_path() -> Path:
    return data_dir() / "ajustes.json"


def load_settings() -> dict[str, Any]:
    try:
        value = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def save_settings(settings: dict[str, Any]) -> None:
    """Los ajustes son una comodidad: si no se pueden guardar, no pasa nada."""
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def save_candidates() -> list[Path]:
    """Sitios habituales del guardado: Windows y Steam con Proton en Linux."""
    home = Path.home()
    found: list[Path] = []
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            found.append(Path(local) / "GeometryDash" / SAVE_NAME)
        found.append(home / "AppData" / "Local" / "GeometryDash" / SAVE_NAME)
    else:
        prefix = Path("steamapps", "compatdata", GD_STEAM_APPID, "pfx", "drive_c", "users", "steamuser",
                      "AppData", "Local", "GeometryDash", SAVE_NAME)
        for steam in (home / ".steam" / "steam", home / ".local" / "share" / "Steam",
                      home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam"):
            found.append(steam / prefix)
    unique: list[Path] = []
    for path in found:
        if path not in unique:
            unique.append(path)
    return unique


def find_save() -> Path | None:
    for path in save_candidates():
        if path.is_file():
            return path
    return None


def gd_running() -> bool | None:
    """True/False si se puede saber si Geometry Dash está abierto; None si no."""
    try:
        if os.name == "nt":
            out = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq GeometryDash.exe", "/NH"],
                capture_output=True, text=True, errors="replace", timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).stdout
            return "geometrydash.exe" in out.lower()
        result = subprocess.run(["pgrep", "-if", "geometrydash"], capture_output=True, timeout=5)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return None
