"""Carga y validación segura del archivo JSON de entrada."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 10 * 1024 * 1024


class InputFormatError(ValueError):
    """Error de formato para el archivo de entrada."""


def load_document(path: str | Path) -> dict[str, Any]:
    """Lee un JSON UTF-8 con límites y valida la estructura mínima."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"No existe el archivo de entrada: {source}")

    size = source.stat().st_size
    if size > MAX_INPUT_BYTES:
        raise InputFormatError(f"Archivo demasiado grande ({size} bytes)")

    try:
        with source.open("r", encoding="utf-8") as handle:
            document = json.load(handle)
    except UnicodeDecodeError as exc:
        raise InputFormatError("El archivo no está codificado como UTF-8") from exc
    except json.JSONDecodeError as exc:
        raise InputFormatError(
            f"JSON inválido en línea {exc.lineno}, columna {exc.colno}: {exc.msg}"
        ) from exc

    if not isinstance(document, dict):
        raise InputFormatError("La raíz del JSON debe ser un objeto")
    for key in ("items", "groups", "triggers"):
        if not isinstance(document.get(key), list):
            raise InputFormatError(f"El campo '{key}' debe ser una lista")

    seen_ids: set[int] = set()
    for index, trigger in enumerate(document["triggers"]):
        if not isinstance(trigger, dict):
            raise InputFormatError(f"El trigger #{index + 1} debe ser un objeto")
        trigger_type = trigger.get("type")
        trigger_id = trigger.get("id")
        if not isinstance(trigger_type, str) or not trigger_type:
            raise InputFormatError(f"El trigger #{index + 1} no tiene tipo válido")
        if not isinstance(trigger_id, int):
            raise InputFormatError(f"El trigger #{index + 1} no tiene id entero")
        if trigger_id in seen_ids:
            raise InputFormatError(f"Id de trigger duplicado: {trigger_id}")
        seen_ids.add(trigger_id)

    return document


def summarize(document: dict[str, Any]) -> dict[str, Any]:
    """Construye el resumen de consola."""
    triggers = document["triggers"]
    ids = [trigger["id"] for trigger in triggers]
    types = Counter(trigger["type"] for trigger in triggers)
    return {
        "format": document.get("format", "<sin formato>"),
        "items": len(document["items"]),
        "groups": len(document["groups"]),
        "triggers": len(triggers),
        "types": dict(sorted(types.items(), key=lambda pair: pair[0])),
        "id_range": (min(ids) if ids else None, max(ids) if ids else None),
    }
