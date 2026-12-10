"""Importación directa en el guardado, con la seguridad del modo sencillo.

Comprueba que Geometry Dash está cerrado y que el guardado no ha cambiado en disco,
pide confirmación, guarda una copia validada, hace copia de seguridad del original y lo
sustituye. ``undo`` restaura esa copia. Lo usan las páginas que escriben directamente
(«Formas»); la de programas tiene su propia versión con mensajes propios.
"""

from __future__ import annotations

from datetime import datetime
from tkinter import messagebox
from typing import TYPE_CHECKING, Callable

from .safe_io import sha256_file
from .user_paths import gd_running, validated_dir

if TYPE_CHECKING:
    from .app import ImporterApp


class QuickImporter:
    def __init__(self, app: "ImporterApp"):
        self.app = app
        self.last_backup = None

    def run(self, slot: str, objects, options, describe: str,
            on_done: Callable[[str], None], on_error: Callable[[str], None]) -> bool:
        """Importa ``objects`` en ``slot``. Devuelve False si no se ha empezado."""
        app, ws = self.app, self.app.ws
        if ws is None or app.busy:
            return False
        if ws.modified:
            messagebox.showwarning("Cambios sin guardar", (
                "Hay cambios hechos en el modo avanzado que aún no se han guardado. Guárdalos o "
                "descártalos en «Guardado» antes de añadir formas."), parent=app)
            return False
        running = gd_running()
        if running:
            messagebox.showwarning("Cierra Geometry Dash", (
                "Geometry Dash está abierto. Si estás en el editor, sal guardando; después cierra el juego "
                "y vuelve a pulsar el botón."), parent=app)
            return False
        try:
            if sha256_file(ws.path) != ws.original_sha256:
                messagebox.showinfo("Tu guardado ha cambiado", (
                    "Geometry Dash ha guardado desde que lo cargué. Lo vuelvo a cargar: "
                    "pulsa el botón otra vez cuando termine."), parent=app)
                app.open_target(ws.path)
                return False
            plan = ws.plan_objects(objects, [o.index for o in objects], slot, options)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("No se puede añadir", str(error), parent=app)
            return False

        name = ws.save.level(slot).name
        lines = [f"Se añadirá {describe} ({plan.count} objetos) al nivel «{name}».", "",
                 "Antes se guarda una copia de seguridad de tu guardado; podrás deshacerlo con un clic."]
        if plan.warnings:
            lines += ["", "Avisos:"] + [f"• {w}" for w in plan.warnings[:8]]
        if running is None:
            lines += ["", "Asegúrate de que Geometry Dash está cerrado."]
        lines += ["", "¿Añadir?"]
        if not messagebox.askyesno("Añadir a Geometry Dash", "\n".join(lines), parent=app):
            return False

        ws.apply_objects(plan, slot)
        folder = app.backup_dir.get()
        copy = validated_dir() / f"CCLocalLevels-{datetime.now():%Y%m%d-%H%M%S-%f}.dat"

        def work():
            copy.parent.mkdir(parents=True, exist_ok=True)
            result = ws.save_copy(copy)
            return ws.replace_original(result.path, folder, confirmed=True)

        def done(backup):
            self.last_backup = backup
            app.log(f"{describe} añadida a «{name}»; copia de seguridad: {backup.path}")
            on_done(name)
            app.open_target(ws.path)

        def failed(error):
            on_error(f"No se ha añadido: {error}\nTu guardado no ha cambiado.")
            app.open_target(ws.path)   # descarta el cambio en memoria

        app.run_task("Añadiendo", work, done, on_error=failed)
        return True

    def undo(self, on_done: Callable[[], None]) -> bool:
        app, ws, backup = self.app, self.app.ws, self.last_backup
        if not (ws and backup) or app.busy:
            return False
        if gd_running():
            messagebox.showwarning("Cierra Geometry Dash", "Cierra Geometry Dash y vuelve a pulsar «Deshacer».",
                                   parent=app)
            return False
        if not messagebox.askyesno("Deshacer", (
            "Tu guardado volverá a estar exactamente como antes de añadirlo. Si has jugado o editado "
            "en Geometry Dash después, esos cambios también se pierden.\n\n¿Deshacer?"), parent=app):
            return False
        folder = app.backup_dir.get()

        def done(_previous):
            self.last_backup = None
            on_done()
            app.open_target(ws.path)

        app.run_task("Deshaciendo", lambda: ws.restore(backup, folder), done)
        return True
