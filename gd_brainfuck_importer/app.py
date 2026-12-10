"""Interfaz gráfica (Tkinter/ttk) de GD Brainfuck Importer.

Dos modos: el sencillo (``simple_view``: guardado, programa, nivel e
«Importar») y el avanzado (las pestañas de siempre). La lógica vive en
``workspace`` y en los módulos de importación; aquí solo hay presentación.
En el modo avanzado nada se escribe en disco sin una acción explícita:
- «Guardar cambios como…» genera un archivo NUEVO y validado.
- «Sustituir original…» solo se habilita tras guardar una copia validada y
  pide confirmación.
"""

from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from collections import Counter
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .gd_keys import is_trigger, object_label
from .group_refs import references_of
from .level_merger import DUPLICATE_POLICIES, ON_DUPLICATE_SKIP, find_duplicates
from .level_objects import LevelObject
from .object_importer import (
    POSITION_AFTER_LAST,
    POSITION_AT,
    POSITION_KEEP,
    POSITION_OFFSET,
    ImportOptions,
    level_objects,
)
from . import ui_theme
from .safe_io import list_backups, sha256_file
from .save_file import SaveFile
from .save_format import decode_save_bytes
from .simple_view import SimpleView
from .user_paths import backup_dir, find_save, load_settings, save_settings, validated_dir
from .workspace import (
    BRAINFUCK_CONVERTER_NOTE,
    Workspace,
    brainfuck_conversion,
    brainfuck_objects,
    load_brainfuck_document,
)

POSITION_LABELS = {
    "Mantener coordenadas": POSITION_KEEP,
    "Desplazar (dx, dy)": POSITION_OFFSET,
    "Colocar en (x, y)": POSITION_AT,
    "Detrás del último objeto": POSITION_AFTER_LAST,
}
MAX_LISTED_OBJECTS = 3000
DAT_TYPES = [("Guardados de GD", "*.dat"), ("Todos los archivos", "*")]


class ImporterApp(tk.Tk):
    def __init__(self, autoload: bool = False):
        super().__init__()
        self.title("GD Brainfuck Importer")
        self.geometry("1040x760")
        self.minsize(820, 620)
        self.fonts = ui_theme.apply(self)
        self.settings = load_settings()
        self.advanced = tk.BooleanVar(value=bool(self.settings.get("advanced", False)))

        # Estado
        self.ws: Workspace | None = None
        self.validated_copy: Path | None = None
        self.data = None                     # JSON de gd-brainfuck (compatibilidad)
        self.busy = False
        self.backup_dir = tk.StringVar(value=str(backup_dir()))
        self.status = tk.StringVar(value="Listo")

        self.target_widgets: list[ttk.Combobox] = []
        # El registro puede llegar desde hilos de trabajo: se encola y se
        # vuelca en el hilo de Tk (Tk no es seguro entre hilos).
        self._log_queue: queue.Queue[str] = queue.Queue()
        self.create_interface()
        self._drain_id = self.after(100, self._drain_log)
        if autoload:
            self.after(150, self.autoload_save)

    def autoload_save(self):
        """Abre (solo lectura) el guardado de GD si está en su sitio habitual."""
        path = find_save()
        if path:
            self.open_target(path)
        else:
            self.simple.no_save_found()

    # ------------------------------------------------------------------
    # Estructura general
    # ------------------------------------------------------------------
    def create_interface(self):
        # La barra de estado se empaqueta primero para que nunca quede oculta.
        bottom = ttk.Frame(self, padding=(14, 6), style="Status.TFrame")
        bottom.pack(side="bottom", fill="x")
        ttk.Frame(self, style="Sep.TFrame", height=1).pack(side="bottom", fill="x")
        self.progress = ttk.Progressbar(bottom, mode="determinate", length=160, value=0)
        self.progress.pack(side="right")
        ttk.Label(bottom, textvariable=self.status, anchor="w", style="Status.TLabel").pack(
            side="left", fill="x", expand=True)

        header = ttk.Frame(self, padding=(20, 12), style="Header.TFrame")
        header.pack(side="top", fill="x")
        ttk.Frame(self, style="Sep.TFrame", height=1).pack(side="top", fill="x")
        ttk.Label(header, text="GD Brainfuck Importer", style="HeaderTitle.TLabel").pack(side="left")
        self.subtitle = ttk.Label(header, text="", style="HeaderMuted.TLabel")
        self.subtitle.pack(side="left", padx=(12, 0), pady=(4, 0))
        ttk.Checkbutton(header, text="Modo avanzado", variable=self.advanced, style="Switch.TCheckbutton",
                        command=self.toggle_mode).pack(side="right")

        self.simple = SimpleView(self)
        self.advanced_view = ttk.Frame(self, padding=(12, 10, 12, 0))
        paned = self.paned = ttk.PanedWindow(self.advanced_view, orient="vertical")
        paned.pack(fill="both", expand=True)
        self._sash_placed = False

        self.notebook = ttk.Notebook(paned)
        paned.add(self.notebook, weight=4)

        self.tab_home = HomeTab(self)
        self.tab_bf = BrainfuckTab(self)
        self.tab_levels = LevelImportTab(self)
        self.tab_objects = ObjectImportTab(self, triggers_only=False)
        self.tab_triggers = ObjectImportTab(self, triggers_only=True)
        self.tab_library = LibraryTab(self)
        self.tab_tools = ToolsTab(self)
        for tab, title in (
            (self.tab_home, "Inicio"),
            (self.tab_bf, "Importar Brainfuck"),
            (self.tab_levels, "Importar niveles"),
            (self.tab_objects, "Importar objetos"),
            (self.tab_triggers, "Importar triggers"),
            (self.tab_library, "Biblioteca de niveles"),
            (self.tab_tools, "Herramientas y diagnóstico"),
        ):
            self.notebook.add(tab, text=title)

        log_frame = ttk.LabelFrame(paned, text="Registro de operaciones", padding=4)
        paned.add(log_frame, weight=1)
        self.log_text = tk.Text(log_frame, height=5, font=(self.fonts["mono"], 9), state="disabled", wrap="word")
        scroll = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")


        self.preview = self.tab_bf.preview   # nombre histórico
        self.show_mode()

    def show_mode(self):
        if self.advanced.get():
            self.simple.pack_forget()
            self.advanced_view.pack(fill="both", expand=True)
            self.subtitle.configure(text="Modo avanzado: niveles, objetos, triggers y herramientas")
            if not self._sash_placed:
                self.after(30, self._place_sash)
        else:
            self.advanced_view.pack_forget()
            self.simple.pack(fill="both", expand=True)
            self.subtitle.configure(text="Lleva tus programas de Brainfuck a Geometry Dash")
            self.simple.update_state()

    def _place_sash(self, tries: int = 40):
        """Deja el registro abajo con ~150 px, cuando el panel ya tiene su altura real."""
        self.update_idletasks()
        height = self.paned.winfo_height()
        if height < 400 and tries:
            self.after(30, self._place_sash, tries - 1)
            return
        self.paned.sashpos(0, max(300, height - 150))
        self._sash_placed = True

    def destroy(self):
        # Cancela el volcado periódico del registro para no dejar un «after» huérfano.
        drain = getattr(self, "_drain_id", None)
        if drain:
            self.after_cancel(drain)
            self._drain_id = None
        super().destroy()

    def toggle_mode(self):
        self.show_mode()
        self.settings["advanced"] = self.advanced.get()
        save_settings(self.settings)

    def log(self, message: str):
        """Seguro desde cualquier hilo."""
        self._log_queue.put(message)

    def _drain_log(self):
        lines = []
        while True:
            try:
                lines.append(self._log_queue.get_nowait())
            except queue.Empty:
                break
        if lines:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", "\n".join(lines) + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self._drain_id = self.after(100, self._drain_log)

    # ------------------------------------------------------------------
    # Tareas en segundo plano (archivos grandes)
    # ------------------------------------------------------------------
    def run_task(self, label: str, work, on_done=None, on_error=None):
        if self.busy:
            messagebox.showinfo("Ocupado", "Espera a que termine la operación en curso.")
            return
        self.busy = True
        self.simple.update_state()
        self.status.set(label + "…")
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        result: dict = {}

        def target():
            try:
                result["value"] = work()
            except Exception as exc:  # noqa: BLE001 — se muestra al usuario
                result["error"] = exc

        thread = threading.Thread(target=target, daemon=True)
        thread.start()

        def poll():
            if thread.is_alive():
                self.after(80, poll)
                return
            self.progress.stop()
            self.progress.configure(mode="determinate", value=0)
            self.busy = False
            self.simple.update_state()
            if "error" in result:
                error = result["error"]
                self.status.set(f"Error: {error}")
                self.log(f"ERROR en «{label}»: {error}")
                messagebox.showerror(label, str(error))
                if on_error:
                    on_error(error)
            else:
                self.status.set(label + ": hecho")
                if on_done:
                    on_done(result.get("value"))

        self.after(80, poll)

    # ------------------------------------------------------------------
    # Guardado de destino
    # ------------------------------------------------------------------
    def require_workspace(self) -> Workspace | None:
        if self.ws is None:
            messagebox.showinfo("Sin guardado", "Primero abre un CCLocalLevels.dat (en «Inicio» o en el modo sencillo).")
            self.notebook.select(self.tab_home)
            return None
        return self.ws

    def open_target(self, path: str | Path):
        def done(ws: Workspace):
            self.ws = ws
            self.validated_copy = None
            ws.listeners.append(self.log)
            for line in ws.log:
                self.log(line)
            self.refresh_all()

        self.run_task("Abriendo guardado", lambda: Workspace.open(path), done)

    def target_level_choices(self) -> list[str]:
        if self.ws is None:
            return []
        return [f"{e.slot} · {e.name}" for e in self.ws.save.levels()]

    @staticmethod
    def slot_of(choice: str) -> str:
        return choice.split(" · ", 1)[0]

    def refresh_all(self):
        choices = self.target_level_choices()
        for combo in self.target_widgets:
            current = combo.get()
            combo["values"] = choices
            if current not in choices:
                combo.set(choices[0] if choices else "")
        self.tab_home.refresh()
        self.tab_library.refresh()
        self.tab_objects.refresh_sources()
        self.tab_triggers.refresh_sources()
        self.simple.on_workspace()

    # Compatibilidad con la versión anterior de la aplicación -------------
    def load_data(self, content):
        self.tab_bf.load_data(content)

    def open_json(self):
        self.tab_bf.open_json()

    def paste_json(self):
        self.tab_bf.paste_json()

    def preview_conversion(self):
        self.tab_bf.preview_conversion()

    def generate_level_file(self):
        self.tab_bf.generate_level_file()

    def show_info(self):
        self.tab_bf.show_info()


# ======================================================================
# Utilidades de interfaz
# ======================================================================

def scrolled_text(parent, height=10) -> tk.Text:
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, pady=4)
    text = tk.Text(frame, height=height, font=(parent.winfo_toplevel().fonts["mono"], 10), wrap="word")
    scroll = ttk.Scrollbar(frame, command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    text.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return text


def set_text(widget: tk.Text, content: str):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", content)


def make_tree(parent, columns, widths, height=12, selectmode="extended") -> ttk.Treeview:
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, pady=4)
    tree = ttk.Treeview(frame, columns=columns, show="headings", height=height, selectmode=selectmode)
    for column, width in zip(columns, widths):
        tree.heading(column, text=column)
        tree.column(column, width=width, stretch=column == columns[-1])
    scroll = ttk.Scrollbar(frame, command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return tree


class PositionPanel(ttk.Frame):
    """Destino + modo de posición + coordenadas."""

    def __init__(self, parent, app: ImporterApp, title="Destino"):
        super().__init__(parent)
        box = ttk.LabelFrame(self, text=title, padding=6)
        box.pack(fill="x")
        ttk.Label(box, text="Nivel de destino:").grid(row=0, column=0, sticky="w")
        self.target = ttk.Combobox(box, state="readonly", width=40)
        self.target.grid(row=0, column=1, columnspan=3, sticky="we", padx=4)
        app.target_widgets.append(self.target)

        ttk.Label(box, text="Posición:").grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.mode = ttk.Combobox(box, state="readonly", values=list(POSITION_LABELS), width=24)
        self.mode.set("Detrás del último objeto")
        self.mode.grid(row=1, column=1, sticky="w", padx=4, pady=(4, 0))
        self.x = tk.StringVar(value="0")
        self.y = tk.StringVar(value="0")
        ttk.Label(box, text="x:").grid(row=1, column=2, sticky="e")
        ttk.Entry(box, textvariable=self.x, width=8).grid(row=1, column=3, sticky="w")
        ttk.Label(box, text="y:").grid(row=1, column=4, sticky="e")
        ttk.Entry(box, textvariable=self.y, width=8).grid(row=1, column=5, sticky="w")
        box.columnconfigure(1, weight=1)

    def options(self, **extra) -> ImportOptions:
        try:
            x, y = float(self.x.get()), float(self.y.get())
        except ValueError as exc:
            raise ValueError("x e y deben ser números") from exc
        return ImportOptions(position_mode=POSITION_LABELS[self.mode.get()], x=x, y=y, **extra)

    def slot(self) -> str:
        if not self.target.get():
            raise ValueError("Elige un nivel de destino")
        return ImporterApp.slot_of(self.target.get())


def confirm_plan(app: ImporterApp, plan, target_name: str) -> bool:
    lines = plan.summary()
    if plan.warnings:
        lines += ["", "Avisos:"] + [f"• {w}" for w in plan.warnings[:15]]
        if len(plan.warnings) > 15:
            lines.append(f"… y {len(plan.warnings) - 15} más (ver registro)")
    lines += ["", f"¿Añadir estos objetos a «{target_name}»?",
              "El cambio se hace en memoria; el archivo se escribe con «Guardar cambios como…»."]
    return messagebox.askyesno("Confirmar importación", "\n".join(lines), parent=app)


# ======================================================================
# Pestañas
# ======================================================================

class HomeTab(ttk.Frame):
    def __init__(self, app: ImporterApp):
        super().__init__(app.notebook, padding=12)
        self.app = app
        ttk.Label(self, text="Guardado de destino", font=(app.fonts["family"], 14, "bold")).pack(anchor="w")
        ttk.Label(self, text=(
            "Importa programas de gd-brainfuck-web, niveles, objetos y triggers en un CCLocalLevels.dat.\n"
            "El guardado original nunca se modifica: los cambios se guardan en un archivo nuevo y validado."
        )).pack(anchor="w", pady=(0, 10))

        row = ttk.Frame(self)
        row.pack(fill="x")
        ttk.Label(row, text="Guardado de destino:").pack(side="left")
        self.path = tk.StringVar()
        ttk.Entry(row, textvariable=self.path).pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(row, text="Abrir…", command=self.browse).pack(side="left")

        row = ttk.Frame(self)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Carpeta de copias de seguridad:").pack(side="left")
        ttk.Entry(row, textvariable=app.backup_dir, width=40).pack(side="left", padx=4)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", pady=8)
        ttk.Button(buttons, text="Crear copia de seguridad", command=self.backup).pack(side="left", padx=2)
        ttk.Button(buttons, text="Guardar cambios como…", command=self.save_copy).pack(side="left", padx=2)
        self.replace_button = ttk.Button(buttons, text="Sustituir original…", command=self.replace, state="disabled")
        self.replace_button.pack(side="left", padx=2)
        ttk.Button(buttons, text="Restaurar copia…", command=self.restore).pack(side="left", padx=2)
        ttk.Button(buttons, text="Descartar cambios", command=self.reload).pack(side="left", padx=2)

        self.info = scrolled_text(self, height=14)
        set_text(self.info, (
            "Ruta habitual del guardado:\n"
            "  Windows: %LOCALAPPDATA%\\GeometryDash\\CCLocalLevels.dat\n"
            "  Linux (Wine/Bottles/Proton): <prefijo>/drive_c/users/<usuario>/AppData/Local/GeometryDash/\n\n"
            "Recomendación: cierra Geometry Dash y trabaja sobre una COPIA del guardado."
        ))

    def browse(self):
        path = filedialog.askopenfilename(title="Abrir CCLocalLevels.dat", filetypes=DAT_TYPES)
        if path:
            self.path.set(path)
            self.app.open_target(path)

    def refresh(self):
        ws = self.app.ws
        if ws is None:
            return
        self.path.set(str(ws.path))
        save = ws.save
        lines = [
            f"Archivo: {ws.path}",
            f"SHA-256 al cargar: {ws.original_sha256}",
            f"Formato: {save.format.describe()}",
            *[f"  nota: {n}" for n in save.format.notes],
            f"Versión del guardado (LLM_02): {save.game_version}",
            f"Niveles: {len(save.levels())}",
            f"Cambios sin guardar: {'sí' if ws.modified else 'no'}",
            f"Última copia validada: {self.app.validated_copy or '—'}",
        ]
        set_text(self.info, "\n".join(lines))
        self.replace_button.configure(state="normal" if self.app.validated_copy else "disabled")

    def backup(self):
        ws = self.app.require_workspace()
        if ws:
            folder = self.app.backup_dir.get()
            self.app.run_task("Copia de seguridad", lambda: ws.backup(folder),
                              lambda info: messagebox.showinfo("Copia creada", f"{info.path}\nSHA-256: {info.sha256}"))

    def save_copy(self):
        ws = self.app.require_workspace()
        if not ws:
            return
        output_dir = validated_dir()
        output_dir.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            title="Guardar copia modificada (archivo nuevo)",
            initialdir=str(output_dir.resolve()),
            initialfile="CCLocalLevels_modificado.dat",
            defaultextension=".dat", filetypes=DAT_TYPES,
        )
        if not path:
            return

        def done(result):
            self.app.validated_copy = result.path
            self.refresh()
            messagebox.showinfo("Copia validada", (
                f"Archivo generado y validado:\n{result.path}\n\nSHA-256: {result.sha256}\n\n"
                "El guardado original no se ha modificado."
            ))

        self.app.run_task("Guardando y validando", lambda: ws.save_copy(path), done)

    def replace(self):
        ws = self.app.require_workspace()
        copy = self.app.validated_copy
        if not ws or not copy:
            return
        ok = messagebox.askyesno("Sustituir el guardado original", (
            f"Se va a SUSTITUIR:\n{ws.path}\n\npor la copia validada:\n{copy}\n\n"
            f"Antes se creará una copia de seguridad en «{self.app.backup_dir.get()}».\n"
            "Cierra Geometry Dash antes de continuar.\n\n¿Sustituir el original?"
        ), icon="warning")
        if not ok:
            return
        folder = self.app.backup_dir.get()

        def done(backup):
            messagebox.showinfo("Original sustituido", f"Copia de seguridad del original:\n{backup.path}")
            self.app.open_target(ws.path)

        self.app.run_task("Sustituyendo original",
                          lambda: ws.replace_original(copy, folder, confirmed=True), done)

    def restore(self):
        ws = self.app.require_workspace()
        if not ws:
            return
        backups = list_backups(self.app.backup_dir.get())
        if not backups:
            messagebox.showinfo("Restaurar", "No hay copias en la carpeta de copias de seguridad.")
            return
        RestoreDialog(self.app, ws, backups)

    def reload(self):
        ws = self.app.ws
        if ws and (not ws.modified or messagebox.askyesno("Descartar", "¿Descartar los cambios en memoria?")):
            self.app.open_target(ws.path)


class RestoreDialog(tk.Toplevel):
    def __init__(self, app: ImporterApp, ws: Workspace, backups):
        super().__init__(app)
        self.title("Restaurar copia de seguridad")
        self.app, self.ws, self.backups = app, ws, backups
        ttk.Label(self, text=f"Restaurar sobre: {ws.path}", padding=8).pack(anchor="w")
        self.tree = make_tree(self, ("Fecha", "SHA-256", "Archivo"), (150, 160, 400), height=8, selectmode="browse")
        for i, b in enumerate(backups):
            self.tree.insert("", "end", iid=str(i), values=(b.created, b.sha256[:16] + "…", b.path))
        ttk.Button(self, text="Restaurar la copia seleccionada", command=self.restore).pack(pady=8)

    def restore(self):
        selection = self.tree.selection()
        if not selection:
            return
        backup = self.backups[int(selection[0])]
        if not messagebox.askyesno("Confirmar", (
            f"Se sustituirá:\n{self.ws.path}\npor:\n{backup.path}\n\n"
            "El archivo actual se guardará antes como otra copia. ¿Continuar?"
        ), icon="warning", parent=self):
            return
        folder = self.app.backup_dir.get()
        self.destroy()
        self.app.run_task("Restaurando", lambda: self.ws.restore(backup, folder),
                          lambda _: self.app.open_target(self.ws.path))


class BrainfuckTab(ttk.Frame):
    def __init__(self, app: ImporterApp):
        super().__init__(app.notebook, padding=10)
        self.app = app
        self.objects: list[LevelObject] = []

        buttons = ttk.Frame(self)
        buttons.pack(fill="x")
        for text, command in (
            ("Abrir JSON", self.open_json),
            ("Pegar JSON", self.paste_json),
            ("Ver información", self.show_info),
            ("Previsualizar conversión", self.preview_conversion),
            ("Generar contenido del nivel (TXT)", self.generate_level_file),
        ):
            ttk.Button(buttons, text=text, command=command).pack(side="left", padx=2)

        self.counters = tk.BooleanVar(value=True)
        ttk.Checkbutton(self, text="Añadir contadores con el valor de cada variable (después de los triggers)",
                        variable=self.counters).pack(anchor="w", pady=(6, 0))
        self.position = PositionPanel(self, app, title="Importar en un nivel de Geometry Dash")
        self.position.pack(fill="x", pady=6)
        row = ttk.Frame(self)
        row.pack(fill="x")
        ttk.Button(row, text="Importar en el nivel seleccionado", command=self.import_into_level).pack(side="left")
        self.counts = tk.StringVar(value="Sin programa cargado")
        ttk.Label(row, textvariable=self.counts).pack(side="left", padx=10)
        ttk.Label(self, text="ℹ " + BRAINFUCK_CONVERTER_NOTE, wraplength=1000).pack(anchor="w", pady=4)

        self.preview = scrolled_text(self, height=16)

    # -- funciones heredadas ------------------------------------------------
    def load_data(self, content):
        data = load_brainfuck_document(text=content)
        self.app.data = data
        self.objects = []
        set_text(self.preview, json.dumps(data, indent=2, ensure_ascii=False))
        self.counts.set(f"{len(data['triggers'])} triggers en el programa")
        self.app.status.set(f"Importado correctamente: {len(data['triggers'])} triggers.")
        self.app.log(f"JSON cargado: {len(data['triggers'])} triggers")

    def open_json(self):
        path = filedialog.askopenfilename(filetypes=[("Archivos JSON", "*.json")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig") as file:
                self.load_data(file.read())
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Error", str(error))

    def paste_json(self):
        try:
            self.load_data(self.app.clipboard_get())
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Error", str(error))

    def _need_data(self, title) -> bool:
        if self.app.data is None:
            messagebox.showinfo(title, "Primero importa un JSON.")
            return False
        return True

    def preview_conversion(self):
        if not self._need_data("Conversión"):
            return
        try:
            conversion = brainfuck_conversion(self.app.data, counters=self.counters.get())
            self.objects = conversion.objects
            output = ["OBJETOS CONVERTIDOS", "=" * 50, ""]
            output += [f"Objeto {i}: {object_label(o.object_id)} · {o.serialize()}"
                       for i, o in enumerate(self.objects, start=1)]
            output += ["", "=" * 50, "NOTAS", "=" * 50, ""] + [f"- {n}" for n in conversion.notes]
            output += ["", "=" * 50, "TEXTO SERIALIZADO", "=" * 50, "",
                       ";".join(o.serialize() for o in self.objects)]
            set_text(self.preview, "\n".join(output))
            triggers = sum(1 for o in self.objects if is_trigger(o.object_id))
            self.counts.set(f"{len(self.objects)} objetos · {triggers} triggers")
            self.app.status.set(f"Conversión completada: {len(self.objects)} objetos.")
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Error de conversión", f"No se pudo convertir el JSON:\n\n{error}")

    def generate_level_file(self):
        if not self._need_data("Generar nivel"):
            return
        try:
            level_content = ";".join(o.serialize() for o in brainfuck_objects(self.app.data, counters=self.counters.get()))
            path = filedialog.asksaveasfilename(
                title="Guardar contenido del nivel", defaultextension=".txt",
                initialfile="gd-level-objects.txt", filetypes=[("Archivo de texto", "*.txt")],
            )
            if not path:
                return
            with open(path, "w", encoding="utf-8") as file:
                file.write(level_content)
            set_text(self.preview, level_content)
            self.app.status.set(f"Contenido generado: {level_content.count(';') + 1} objetos.")
            messagebox.showinfo("Generación completada", (
                f"Se ha guardado el contenido del nivel en:\n{path}\n\n"
                "Este archivo contiene los objetos serializados. NO es un nivel "
                "importable: para importarlo usa «Importar en el nivel seleccionado»."
            ))
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Error al generar", f"No se pudo generar el contenido:\n\n{error}")

    def show_info(self):
        if not self._need_data("Información"):
            return
        triggers = self.app.data["triggers"]
        counts = Counter(t["type"] for t in triggers)
        messagebox.showinfo("Información del programa", (
            f"Triggers: {len(triggers)}\n"
            f"Pickup: {counts.get('Pickup', 0)}\nSpawn: {counts.get('Spawn', 0)}\nCount: {counts.get('Count', 0)}\n"
            f"Grupos: {len(self.app.data.get('groups', []))}\n"
            f"Items: {len(self.app.data.get('items', []))}\n"
            f"Advertencias: {len(self.app.data.get('warnings', []))}"
        ))

    # -- importación ------------------------------------------------------------
    def import_into_level(self):
        ws = self.app.require_workspace()
        if not ws or not self._need_data("Importar"):
            return
        try:
            objects = brainfuck_objects(self.app.data, counters=self.counters.get())
            slot = self.position.slot()
            plan = ws.plan_objects(objects, [o.index for o in objects], slot,
                                   self.position.options(include_dependencies=False))
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Importar", str(error))
            return
        name = ws.save.level(slot).name
        if confirm_plan(self.app, plan, name):
            ws.apply_objects(plan, slot)
            self.app.refresh_all()
            self.app.status.set(f"{plan.count} objetos añadidos a «{name}» (sin guardar todavía)")


class LevelImportTab(ttk.Frame):
    def __init__(self, app: ImporterApp):
        super().__init__(app.notebook, padding=10)
        self.app = app
        self.source: SaveFile | None = None

        row = ttk.Frame(self)
        row.pack(fill="x")
        ttk.Button(row, text="Abrir archivo de niveles (.dat)…", command=self.open_source).pack(side="left")
        self.source_label = tk.StringVar(value="Sin archivo de origen")
        ttk.Label(row, textvariable=self.source_label).pack(side="left", padx=8)

        self.tree = make_tree(self, ("Slot", "Nombre", "Autor", "Objetos", "¿Duplicado?"),
                              (60, 260, 140, 90, 300), height=14)
        row = ttk.Frame(self)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Si ya existe un nivel con el mismo nombre:").pack(side="left")
        self.policy = ttk.Combobox(row, state="readonly", values=list(DUPLICATE_POLICIES), width=12)
        self.policy.set(ON_DUPLICATE_SKIP)
        self.policy.pack(side="left", padx=4)
        ttk.Button(row, text="Importar seleccionados", command=self.import_selected).pack(side="left", padx=8)
        ttk.Label(self, text=(
            "Los niveles se copian enteros (nombre, descripción, autor, dificultad y demás datos). "
            "Los nuevos aparecen arriba (k_0), como hace GD. Los niveles existentes se conservan."
        ), wraplength=1000).pack(anchor="w")

    def open_source(self):
        path = filedialog.askopenfilename(title="Archivo de niveles de origen", filetypes=DAT_TYPES)
        if path:
            self.app.run_task("Leyendo origen", lambda: SaveFile.load(path), lambda s: self.show_source(s, path))

    def show_source(self, save: SaveFile, path):
        self.source = save
        self.source_label.set(f"{path} · {len(save.levels())} niveles")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        if self.source is None:
            return
        dups = {}
        if self.app.ws:
            dups = {d.source_slot: d for d in find_duplicates(self.source.levels(), self.app.ws.save)}
        for entry in self.source.levels():
            dup = dups.get(entry.slot)
            note = ""
            if dup:
                note = f"sí ({', '.join(dup.target_slots)})" + (" · mismo contenido" if dup.same_content else "")
            count = "sin k4"
            if entry.has_data:
                try:
                    count = str(len(entry.content().objects))
                except Exception:  # noqa: BLE001
                    count = "ilegible"
            self.tree.insert("", "end", iid=entry.slot, values=(entry.slot, entry.name, entry.author, count, note))

    def import_selected(self):
        ws = self.app.require_workspace()
        if not ws or self.source is None:
            return
        slots = list(self.tree.selection())
        if not slots:
            messagebox.showinfo("Importar niveles", "Selecciona uno o varios niveles.")
            return
        policy = self.policy.get()
        if not messagebox.askyesno("Importar niveles", (
            f"¿Importar {len(slots)} nivel(es) con la política «{policy}» para duplicados?\n"
            "El cambio se hace en memoria hasta «Guardar cambios como…»."
        )):
            return
        try:
            result = ws.import_levels(self.source, slots, policy)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Importar niveles", str(error))
            return
        self.app.refresh_all()
        self.refresh()
        messagebox.showinfo("Importar niveles", "\n".join(result.summary()))


class ObjectImportTab(ttk.Frame):
    def __init__(self, app: ImporterApp, triggers_only: bool):
        super().__init__(app.notebook, padding=10)
        self.app = app
        self.triggers_only = triggers_only
        self.external: SaveFile | None = None
        self.objects: list[LevelObject] = []
        self.filtered: list[int] = []
        self._select_all_filtered = False

        source = ttk.LabelFrame(self, text="Origen", padding=6)
        source.pack(fill="x")
        self.source_kind = tk.StringVar(value="target")
        ttk.Radiobutton(source, text="Guardado de destino", variable=self.source_kind, value="target",
                        command=self.refresh_sources).grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(source, text="Otro archivo:", variable=self.source_kind, value="external",
                        command=self.refresh_sources).grid(row=0, column=1, sticky="w")
        ttk.Button(source, text="Abrir…", command=self.open_external).grid(row=0, column=2, padx=4)
        self.external_label = tk.StringVar(value="—")
        ttk.Label(source, textvariable=self.external_label).grid(row=0, column=3, sticky="w")
        ttk.Label(source, text="Nivel de origen:").grid(row=1, column=0, sticky="w", pady=4)
        self.source_level = ttk.Combobox(source, state="readonly", width=40)
        self.source_level.grid(row=1, column=1, columnspan=2, sticky="we")
        ttk.Button(source, text="Cargar objetos", command=self.load_objects).grid(row=1, column=3, sticky="w", padx=4)

        filters = ttk.Frame(self)
        filters.pack(fill="x", pady=4)
        ttk.Label(filters, text="Filtro:").pack(side="left")
        self.filter_kind = ttk.Combobox(filters, state="readonly", width=16,
                                        values=["Triggers"] if triggers_only else
                                        ["Todos", "Triggers", "Grupo", "ID de objeto"])
        self.filter_kind.set("Triggers" if triggers_only else "Todos")
        self.filter_kind.pack(side="left", padx=4)
        self.filter_value = tk.StringVar()
        ttk.Entry(filters, textvariable=self.filter_value, width=8).pack(side="left")
        ttk.Button(filters, text="Aplicar filtro", command=self.apply_filter).pack(side="left", padx=4)
        ttk.Button(filters, text="Seleccionar todos los filtrados", command=self.select_filtered).pack(side="left", padx=4)
        self.counts = tk.StringVar(value="")
        ttk.Label(filters, textvariable=self.counts).pack(side="left", padx=8)

        self.tree = make_tree(self, ("#", "Tipo", "X", "Y", "Grupos (57)", "Referencias (51/71)"),
                              (60, 170, 70, 70, 160, 300), height=7)

        options = ttk.Frame(self)
        options.pack(fill="x")
        self.include_deps = tk.BooleanVar(value=True)
        self.remap = tk.BooleanVar(value=False)
        self.remap_links = tk.BooleanVar(value=True)
        ttk.Checkbutton(options, text="Incluir dependencias (objetos de los grupos a los que apuntan)",
                        variable=self.include_deps).pack(anchor="w")
        ttk.Checkbutton(options, text="Remapear grupos en conflicto (usa claves 57/51/71 NO verificadas en el juego)",
                        variable=self.remap).pack(anchor="w")
        ttk.Checkbutton(options, text="Renumerar enlaces (108) que coincidan con el destino (GD los renumera al guardar)",
                        variable=self.remap_links).pack(anchor="w")
        self.position = PositionPanel(self, app)
        self.position.pack(fill="x", pady=4)
        row = ttk.Frame(self)
        row.pack(fill="x")
        ttk.Button(row, text="Analizar dependencias y conflictos", command=self.analyze).pack(side="left")
        ttk.Button(row, text="Importar selección", command=self.import_selection).pack(side="left", padx=6)
        self.report = scrolled_text(self, height=8)

    # -- origen ------------------------------------------------------------------
    def source_save(self) -> SaveFile | None:
        if self.source_kind.get() == "external":
            return self.external
        return self.app.ws.save if self.app.ws else None

    def open_external(self):
        path = filedialog.askopenfilename(title="Guardado de origen", filetypes=DAT_TYPES)
        if not path:
            return

        def done(save):
            self.external = save
            self.external_label.set(f"{Path(path).name} · {len(save.levels())} niveles")
            self.source_kind.set("external")
            self.refresh_sources()

        self.app.run_task("Leyendo origen", lambda: SaveFile.load(path), done)

    def refresh_sources(self):
        save = self.source_save()
        values = [f"{e.slot} · {e.name}" for e in save.levels()] if save else []
        self.source_level["values"] = values
        if self.source_level.get() not in values:
            self.source_level.set(values[0] if values else "")

    def load_objects(self):
        save = self.source_save()
        if save is None or not self.source_level.get():
            messagebox.showinfo("Objetos", "Elige un guardado y un nivel de origen.")
            return
        entry = save.level(ImporterApp.slot_of(self.source_level.get()))

        def done(objects):
            self.objects = objects
            self.app.log(f"Origen «{entry.name}»: {len(objects)} objetos")
            self._select_all_filtered = False
            self.apply_filter()

        self.app.run_task("Leyendo objetos", lambda: level_objects(entry), done)

    # -- lista ---------------------------------------------------------------------
    def apply_filter(self):
        kind = self.filter_kind.get()
        value = self.filter_value.get().strip()
        try:
            if kind == "Triggers":
                self.filtered = [o.index for o in self.objects if is_trigger(o.object_id)]
            elif kind == "Grupo":
                group = int(value)
                self.filtered = [o.index for o in self.objects if group in o.groups]
            elif kind == "ID de objeto":
                self.filtered = [o.index for o in self.objects if o.object_id == value]
            else:
                self.filtered = [o.index for o in self.objects]
        except ValueError:
            messagebox.showinfo("Filtro", "Escribe un número de grupo válido.")
            return
        self.tree.delete(*self.tree.get_children())
        for index in self.filtered[:MAX_LISTED_OBJECTS]:
            obj = self.objects[index]
            refs, unknown = references_of(obj)
            ref_text = ", ".join(f"{r.key}→{r.group}" for r in refs)
            if unknown:
                ref_text += (" · " if ref_text else "") + ", ".join(f"{u.key}={u.value}?" for u in unknown)
            self.tree.insert("", "end", iid=str(index), values=(
                index, object_label(obj.object_id), obj.get("2", ""), obj.get("3", ""),
                obj.get("57", ""), ref_text,
            ))
        triggers = sum(1 for i in self.filtered if is_trigger(self.objects[i].object_id))
        shown = min(len(self.filtered), MAX_LISTED_OBJECTS)
        self.counts.set(
            f"{len(self.objects)} objetos en el nivel · {len(self.filtered)} filtrados "
            f"({triggers} triggers) · mostrando {shown}"
        )

    def select_filtered(self):
        self.tree.selection_set(self.tree.get_children())
        self._select_all_filtered = True

    def selected_indices(self) -> list[int]:
        # «Seleccionar todos los filtrados» incluye también los que no caben
        # en la lista (más de MAX_LISTED_OBJECTS).
        if self._select_all_filtered and len(self.tree.selection()) == len(self.tree.get_children()):
            return list(self.filtered)
        return [int(i) for i in self.tree.selection()]

    # -- plan / importación -------------------------------------------------------------
    def make_plan(self):
        ws = self.app.require_workspace()
        if not ws:
            return None, None
        selected = self.selected_indices()
        if not selected:
            messagebox.showinfo("Importar", "Selecciona objetos en la lista.")
            return None, None
        slot = self.position.slot()
        options = self.position.options(include_dependencies=self.include_deps.get(),
                                        remap_groups=self.remap.get(),
                                        remap_links=self.remap_links.get())
        return ws, (ws.plan_objects(self.objects, selected, slot, options), slot)

    def analyze(self):
        try:
            ws, result = self.make_plan()
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Analizar", str(error))
            return
        if not result:
            return
        plan, _ = result
        text = plan.summary()
        if plan.warnings:
            text += ["", "Avisos de dependencias y conflictos:"] + [f"• {w}" for w in plan.warnings]
        set_text(self.report, "\n".join(text))

    def import_selection(self):
        try:
            ws, result = self.make_plan()
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Importar", str(error))
            return
        if not result:
            return
        plan, slot = result
        name = ws.save.level(slot).name
        if confirm_plan(self.app, plan, name):
            ws.apply_objects(plan, slot)
            set_text(self.report, "\n".join(plan.summary() + [""] + [f"• {w}" for w in plan.warnings]))
            self.app.refresh_all()
            self.app.status.set(f"{plan.count} objetos añadidos a «{name}» (sin guardar todavía)")


class LibraryTab(ttk.Frame):
    def __init__(self, app: ImporterApp):
        super().__init__(app.notebook, padding=10)
        self.app = app
        ttk.Button(self, text="Contar objetos de todos los niveles", command=self.count_all).pack(anchor="w")
        self.tree = make_tree(self, ("Slot", "Nombre", "Autor", "Objetos", "Datos (k4)"),
                              (60, 280, 160, 100, 120), height=12, selectmode="browse")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.show_details())
        self.details = scrolled_text(self, height=12)
        self.counts: dict[str, str] = {}

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        if not self.app.ws:
            return
        for entry in self.app.ws.save.levels():
            self.tree.insert("", "end", iid=entry.slot, values=(
                entry.slot, entry.name, entry.author,
                self.counts.get(entry.slot + entry.name, "—"),
                "sí" if entry.has_data else "no",
            ))

    def count_all(self):
        ws = self.app.require_workspace()
        if not ws:
            return

        def work():
            result = {}
            for entry in ws.save.levels():
                key = entry.slot + entry.name
                try:
                    result[key] = str(len(entry.content().objects)) if entry.has_data else "sin k4"
                except Exception:  # noqa: BLE001
                    result[key] = "ilegible"
            return result

        def done(result):
            self.counts = result
            self.refresh()

        self.app.run_task("Contando objetos", work, done)

    def show_details(self):
        ws = self.app.ws
        selection = self.tree.selection()
        if not ws or not selection:
            return
        entry = ws.save.level(selection[0])
        lines = [f"{entry.slot}: {entry.name}", f"Autor: {entry.author}"]
        if entry.description:
            lines.append(f"Descripción: {entry.description}")
        lines += ["", "Metadatos (se conservan tal cual al importar):"]
        lines += [f"  {k:<6} <{t}> {v[:80]}" for k, t, v in entry.metadata()]
        if entry.has_data:
            try:
                objects = level_objects(entry)
                kinds = Counter(object_label(o.object_id) for o in objects)
                triggers = sum(1 for o in objects if is_trigger(o.object_id))
                lines += ["", f"Objetos: {len(objects)} · triggers: {triggers}", "Tipos más frecuentes:"]
                lines += [f"  {c:>7}  {label}" for label, c in kinds.most_common(12)]
            except Exception as exc:  # noqa: BLE001
                lines.append(f"No se pudieron leer los objetos: {exc}")
        else:
            lines.append("\nSin datos (k4): ábrelo y guárdalo en el editor de GD antes de importar en él.")
        set_text(self.details, "\n".join(lines))


class ToolsTab(ttk.Frame):
    def __init__(self, app: ImporterApp):
        super().__init__(app.notebook, padding=10)
        self.app = app
        row = ttk.Frame(self)
        row.pack(fill="x")
        for text, command in (
            ("Detectar formato de un archivo…", self.detect),
            ("Comprobar un guardado completo…", self.check),
            ("Calcular SHA-256…", self.sha),
            ("Listar copias de seguridad", self.backups),
        ):
            ttk.Button(row, text=text, command=command).pack(side="left", padx=2)
        self.output = scrolled_text(self, height=20)
        set_text(self.output, (
            "Estado de verificación de las claves de GD usadas por el importador:\n"
            "  observadas: 1 (ID de objeto), 2 (X), 3 (Y), estructura del guardado y del k4.\n"
            "  verificado en GD 2.1 (inject1–3): carga de archivos escritos por el importador e\n"
            "    importación de objetos conservando claves, valores y orden (salvo 108, que GD renumera).\n"
            "  hipótesis: 57 (grupos), 51/71 (grupo objetivo), 80 (item), 108 (enlace), IDs de triggers.\n"
            "Las hipótesis solo se usan para avisar y filtrar, salvo que actives el remapeo de grupos."
        ))

    def _ask(self):
        return filedialog.askopenfilename(filetypes=DAT_TYPES)

    def detect(self):
        path = self._ask()
        if not path:
            return

        def work():
            decoded = decode_save_bytes(Path(path).read_bytes())
            return decoded

        def done(decoded):
            lines = [f"Archivo: {path}", f"Formato: {decoded.format.describe()}",
                     f"Cabecera XML: {decoded.format.xml_declaration!r}",
                     f"Tamaño del XML: {len(decoded.xml)} bytes"]
            lines += [f"Nota: {n}" for n in decoded.format.notes]
            set_text(self.output, "\n".join(lines))

        self.app.run_task("Detectando formato", work, done)

    def check(self):
        path = self._ask()
        if not path:
            return

        def work():
            save = SaveFile.load(path)
            problems = []
            for entry in save.levels():
                if entry.has_data:
                    try:
                        entry.content()
                    except Exception as exc:  # noqa: BLE001
                        problems.append(f"{entry.slot} «{entry.name}»: {exc}")
            return save, problems

        def done(result):
            save, problems = result
            lines = [f"Archivo: {path}", f"Formato: {save.format.describe()}",
                     f"Niveles: {len(save.levels())}", f"Problemas: {len(problems)}"] + problems
            set_text(self.output, "\n".join(lines))

        self.app.run_task("Comprobando guardado", work, done)

    def sha(self):
        path = filedialog.askopenfilename()
        if path:
            self.app.run_task("SHA-256", lambda: sha256_file(path),
                              lambda d: set_text(self.output, f"{path}\nSHA-256: {d}"))

    def backups(self):
        items = list_backups(self.app.backup_dir.get())
        lines = [f"Carpeta: {Path(self.app.backup_dir.get()).resolve()}", ""]
        lines += [f"{b.created}  {b.sha256[:16]}…  {b.path}" for b in items] or ["(ninguna copia)"]
        set_text(self.output, "\n".join(lines))


def main() -> int:
    ImporterApp(autoload=True).mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
