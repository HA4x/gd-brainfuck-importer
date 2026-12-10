"""Aviso de nueva versión: consulta la última release publicada en GitHub.

Una sola petición GET a la API pública de GitHub, sin datos del usuario (solo
un User-Agent genérico con la versión). Si falla (sin internet, límite de la
API…), no pasa nada: la app sigue igual y no avisa.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass

from . import __version__

REPOSITORY = "HA4x/gd-brainfuck-importer"
LATEST_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPOSITORY}/releases/latest"
TIMEOUT = 6


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    name: str


def parse_version(text: str) -> tuple[int, ...] | None:
    """«v0.4.0» → (0, 4, 0). None si no es una versión numérica."""
    match = re.fullmatch(r"v?(\d+(?:\.\d+)*)", text.strip())
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def is_newer(candidate: str, current: str = __version__) -> bool:
    new, old = parse_version(candidate), parse_version(current)
    if new is None or old is None:
        return False
    width = max(len(new), len(old))
    return new + (0,) * (width - len(new)) > old + (0,) * (width - len(old))


def latest_release(opener=urllib.request.urlopen) -> Release | None:
    """Última release estable publicada, o None si no se puede saber."""
    request = urllib.request.Request(LATEST_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"gd-brainfuck-importer/{__version__}",
    })
    try:
        with opener(request, timeout=TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 — sin conexión o respuesta rara: no se avisa
        return None
    if not isinstance(data, dict):
        return None
    tag = str(data.get("tag_name") or "")
    if data.get("draft") or data.get("prerelease") or parse_version(tag) is None:
        return None
    return Release(version=tag.lstrip("v"), url=str(data.get("html_url") or RELEASES_PAGE),
                   name=str(data.get("name") or tag))


def check_for_update(opener=urllib.request.urlopen) -> Release | None:
    """La release si es más nueva que la versión instalada; si no, None."""
    release = latest_release(opener)
    return release if release and is_newer(release.version) else None
