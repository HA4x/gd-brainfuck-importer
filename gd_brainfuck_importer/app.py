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
import math
import queue
import threading
import webbrowser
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
from . import __version__, ui_theme, updates
from .safe_io import list_backups, sha256_file
from .save_file import SaveFile
from .save_format import decode_save_bytes
from .shapes import UNIT, SpikeSphere, free_spot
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


# Páginas: clave → (título, subtítulo, icono)
PAGES = {
    "simple": ("Importar un programa", "De gd-brainfuck-web a tu nivel de Geometry Dash en tres pasos", "import"),
    "home": ("Guardado", "Abrir, guardar copias validadas, sustituir y restaurar", "save"),
    "bf": ("Brainfuck", "Conversión con todas las opciones: vista previa, posición y TXT", "code"),
    "levels": ("Importar niveles", "Copia niveles completos desde otro guardado", "levels"),
    "objects": ("Importar objetos", "Objetos de otro nivel, con sus dependencias", "objects"),
    "triggers": ("Importar triggers", "Solo triggers, con sus grupos", "triggers"),
    "shapes": ("Formas", "Esfera de pinchos generada y colocada en tu nivel", "shapes"),
    "library": ("Biblioteca de niveles", "Todos los niveles del guardado y su contenido", "library"),
    "tools": ("Herramientas", "Formato, comprobaciones, SHA-256 y copias de seguridad", "tools"),
}
SIDEBAR_WIDTH = 236


class ImporterApp(tk.Tk):
    def __init__(self, autoload: bool = False, check_updates: bool = False):
        super().__init__()
        self.title("GD Brainfuck Importer")
        self.geometry("1200x800")
        self.minsize(1000, 660)
        self.theme = self.fonts = ui_theme.apply(self)
        try:
            self.iconphoto(True, self.theme.images["logo"])
        except tk.TclError:
            pass
        self.settings = load_settings()
        self.advanced = tk.BooleanVar(value=bool(self.settings.get("advanced", False)))
        self.notify_updates = tk.BooleanVar(value=bool(self.settings.get("check_updates", True)))
        self.available_update = None

        # Estado
        self.ws: Workspace | None = None
        self.validated_copy: Path | None = None
        self.data = None                     # JSON de gd-brainfuck (compatibilidad)
        self.busy = False
        self.backup_dir = tk.StringVar(value=str(backup_dir()))
        self.status = tk.StringVar(value="Listo")
        self.page = "simple"

        self.target_widgets: list[ttk.Combobox] = []
        # El registro puede llegar desde hilos de trabajo: se encola y se
        # vuelca en el hilo de Tk (Tk no es seguro entre hilos).
        self._log_queue: queue.Queue[str] = queue.Queue()
        self.create_interface()
        ui_theme.dark_title_bar(self)
        self._drain_id = self.after(100, self._drain_log)
        if autoload:
            self.after(150, self.autoload_save)
        if check_updates and self.notify_updates.get():
            self.after(800, self.check_updates)

    # -- aviso de nueva versión -------------------------------------------------
    def check_updates(self):
        """Pregunta a GitHub en segundo plano; si hay una versión nueva, la anuncia."""
        result: list = []
        thread = threading.Thread(target=lambda: result.append(updates.check_for_update()), daemon=True)
        thread.start()

        def poll():
            if thread.is_alive():
                self.after(300, poll)
            elif result and result[0]:
                self.show_update(result[0])
        self.after(300, poll)

    def show_update(self, release):
        self.available_update = release
        self.update_version.configure(text=f"Versión {release.version} disponible")
        self.update_box.pack(side="bottom", fill="x", padx=12, pady=(0, 12))
        self.log(f"Hay una versión nueva: {release.version} (tienes la {__version__}) · {release.url}")

    def open_update(self):
        if self.available_update:
            webbrowser.open(self.available_update.url)

    def toggle_update_notice(self):
        self.settings["check_updates"] = self.notify_updates.get()
        save_settings(self.settings)
        if not self.notify_updates.get():
            self.update_box.pack_forget()

    def autoload_save(self):
        """Abre (solo lectura) el guardado de GD si está en su sitio habitual."""
        path = find_save()
        if path:
            self.open_target(path)
        else:
            self.simple.no_save_found()

    # ------------------------------------------------------------------
    # Estructura general: barra lateral | cabecera + contenido
    # ------------------------------------------------------------------
    def create_interface(self):
        t = self.theme
        side = ttk.Frame(self, style="Side.TFrame", width=SIDEBAR_WIDTH)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        ttk.Frame(self, style="Line.TFrame", width=1).pack(side="left", fill="y")

        brand = ttk.Frame(side, style="Side.TFrame", padding=(20, 22, 16, 26))
        brand.pack(fill="x")
        ttk.Label(brand, image=t.images["logo"], style="Logo.TLabel").pack(side="left")
        names = ttk.Frame(brand, style="Side.TFrame")
        names.pack(side="left", padx=(12, 0))
        ttk.Label(names, text="GD Brainfuck", style="Brand.TLabel").pack(anchor="w")
        ttk.Label(names, text="Importer", style="SideMuted.TLabel").pack(anchor="w")

        nav = ttk.Frame(side, style="Side.TFrame", padding=(12, 0))
        nav.pack(fill="x")
        self.nav_items: dict[str, ui_theme.Pressable] = {}

        def item(parent, key):
            title, _sub, icon = PAGES[key]
            widget = ui_theme.Pressable(parent, t, "Nav", title, icon=icon, command=lambda: self.go(key))
            widget.pack(fill="x", pady=2)
            self.nav_items[key] = widget
        item(nav, "simple")
        self.nav_advanced = ttk.Frame(side, style="Side.TFrame", padding=(12, 0))
        ttk.Label(self.nav_advanced, text="AVANZADO", style="SideSection.TLabel").pack(anchor="w", padx=12,
                                                                                        pady=(22, 6))
        for key in ("home", "bf", "levels", "objects", "triggers", "shapes", "library", "tools"):
            item(self.nav_advanced, key)

        foot = ttk.Frame(side, style="Side.TFrame", padding=(22, 14, 16, 18))
        foot.pack(side="bottom", fill="x")
        ttk.Checkbutton(foot, text="Modo avanzado", variable=self.advanced, style="SideSwitch.TCheckbutton",
                        command=self.toggle_mode).pack(anchor="w")
        ttk.Checkbutton(foot, text="Avisar de versiones nuevas", variable=self.notify_updates,
                        style="SideSwitchSmall.TCheckbutton", command=self.toggle_update_notice).pack(
            anchor="w", pady=(8, 0))
        ttk.Label(foot, text=f"Versión {__version__}", style="Version.TLabel").pack(anchor="w", pady=(10, 0))
        ttk.Frame(side, style="Line.TFrame", height=1).pack(side="bottom", fill="x")

        # Aviso de nueva versión (oculto hasta que GitHub diga que hay una)
        self.update_box = ttk.Frame(side, style="Card.TFrame", padding=(14, 12))
        head = ttk.Frame(self.update_box)
        head.pack(fill="x")
        ttk.Label(head, text=t.icon("import"), style="IconPurple.TLabel").pack(side="left")
        self.update_version = ttk.Label(head, text="", style="Strong.TLabel")
        self.update_version.pack(side="left", padx=(8, 0))
        ttk.Label(self.update_box, text=f"Tienes la {__version__}.", style="CardMuted.TLabel").pack(
            anchor="w", pady=(4, 10))
        ttk.Button(self.update_box, text="Descargar", style="AccentSmall.TButton",
                   command=self.open_update).pack(fill="x")

        main = ttk.Frame(self, style="Bg.TFrame")
        main.pack(side="left", fill="both", expand=True)
        top = ttk.Frame(main, style="Bg.TFrame", padding=(32, 26, 32, 18))
        top.pack(fill="x")
        titles = ttk.Frame(top, style="Bg.TFrame")
        titles.pack(side="left", fill="x", expand=True)
        self.page_title = ttk.Label(titles, style="H1.TLabel")
        self.page_title.pack(anchor="w")
        self.page_subtitle = ttk.Label(titles, style="Sub.TLabel")
        self.page_subtitle.pack(anchor="w", pady=(2, 0))

        pill = ttk.Frame(top, style="Pill.TFrame", padding=(14, 7))
        pill.pack(side="right", anchor="n", pady=(6, 0))
        self.status_dot = ttk.Label(pill, text="●", style="DotIdle.TLabel")
        self.status_dot.pack(side="left", padx=(0, 8))
        ttk.Label(pill, textvariable=self.status, style="PillText.TLabel").pack(side="left")
        self.progress = ttk.Progressbar(pill, mode="determinate", length=70, value=0)

        self.content = ttk.Frame(main, style="Bg.TFrame", padding=(32, 0, 32, 28))
        self.content.pack(fill="both", expand=True)
        self.simple = SimpleView(self, self.content)
        self.advanced_view = ttk.Frame(self.content, style="Bg.TFrame")
        paned = self.paned = ttk.PanedWindow(self.advanced_view, orient="vertical")
        paned.pack(fill="both", expand=True)
        self._sash_placed = False

        pages_card = ttk.Frame(paned, style="Card.TFrame", padding=8)
        paned.add(pages_card, weight=4)
        self.notebook = ttk.Notebook(pages_card, style="Pages.TNotebook")
        self.notebook.pack(fill="both", expand=True)

        self.tab_home = HomeTab(self)
        self.tab_bf = BrainfuckTab(self)
        self.tab_levels = LevelImportTab(self)
        self.tab_objects = ObjectImportTab(self, triggers_only=False)
        self.tab_triggers = ObjectImportTab(self, triggers_only=True)
        self.tab_shapes = ShapesTab(self)
        self.tab_library = LibraryTab(self)
        self.tab_tools = ToolsTab(self)
        self.page_tabs = {"home": self.tab_home, "bf": self.tab_bf, "levels": self.tab_levels,
                          "objects": self.tab_objects, "triggers": self.tab_triggers,
                          "shapes": self.tab_shapes,
                          "library": self.tab_library, "tools": self.tab_tools}
        for key, tab in self.page_tabs.items():
            self.notebook.add(tab, text=PAGES[key][0])
        self.notebook.bind("<<NotebookTabChanged>>", self._tab_changed)

        log_card = ttk.Frame(paned, style="Card.TFrame", padding=(16, 12, 12, 12))
        paned.add(log_card, weight=1)
        ttk.Label(log_card, text="REGISTRO DE OPERACIONES", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        log_frame = ttk.Frame(log_card)
        log_frame.pack(fill="both", expand=True)
        self.log_text = tk.Text(log_frame, height=5, font=(t.mono, 9), state="disabled", wrap="word",
                                highlightthickness=0, background=ui_theme.P["panel"], padx=2, pady=2)
        scroll = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.preview = self.tab_bf.preview   # nombre histórico
        self.show_mode()

    def go(self, key: str):
        """Muestra una página («simple» o una de las avanzadas)."""
        if key != "simple" and not self.advanced.get():
            key = "simple"
        self.page = key
        if key == "simple":
            self.advanced_view.pack_forget()
            self.simple.pack(fill="both", expand=True)
            self.simple.update_state()
        else:
            self.simple.pack_forget()
            self.advanced_view.pack(fill="both", expand=True)
            if str(self.notebook.select()) != str(self.page_tabs[key]):
                self.notebook.select(self.page_tabs[key])
            if not self._sash_placed:
                self.after(30, self._place_sash)
        title, subtitle, _icon = PAGES[key]
        self.page_title.configure(text=title)
        self.page_subtitle.configure(text=subtitle)
        for name, widget in self.nav_items.items():
            widget.set_selected(name == key)

    def _tab_changed(self, _event=None):
        current = str(self.notebook.select())
        for key, tab in self.page_tabs.items():
            if str(tab) == current and self.page != "simple" and self.page != key:
                self.go(key)

    def show_mode(self):
        if self.advanced.get():
            self.nav_advanced.pack(fill="x")
            self.go("home" if self.page == "simple" else self.page)
        else:
            self.nav_advanced.pack_forget()
            self.go("simple")

    def _place_sash(self, tries: int = 40):
        """Deja el registro abajo con ~170 px, cuando el panel ya tiene su altura real."""
        self.update_idletasks()
        height = self.paned.winfo_height()
        if height < 400 and tries:
            self.after(30, self._place_sash, tries - 1)
            return
        self.paned.sashpos(0, max(300, height - 170))
        self._sash_placed = True

    def set_status_kind(self, kind: str):
        self.status_dot.configure(style=f"Dot{kind}.TLabel")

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
        self.set_status_kind("Busy")
        self.progress.configure(mode="indeterminate")
        self.progress.pack(side="left", padx=(12, 0))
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
            self.progress.pack_forget()
            self.busy = False
            self.simple.update_state()
            if "error" in result:
                error = result["error"]
                self.status.set(f"Error: {error}")
                self.set_status_kind("Error")
                self.log(f"ERROR en «{label}»: {error}")
                messagebox.showerror(label, str(error))
                if on_error:
                    on_error(error)
            else:
                self.status.set(label + ": hecho")
                self.set_status_kind("Ok")
                if on_done:
                    on_done(result.get("value"))

        self.after(80, poll)

    # ------------------------------------------------------------------
    # Guardado de destino
    # ------------------------------------------------------------------
    def require_workspace(self) -> Workspace | None:
        if self.ws is None:
            messagebox.showinfo("Sin guardado", "Primero abre un CCLocalLevels.dat (en «Inicio» o en el modo sencillo).")
            if self.advanced.get():
                self.go("home")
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
        ttk.Label(self, text="ℹ " + BRAINFUCK_CONVERTER_NOTE, wraplength=820).pack(anchor="w", pady=4)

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


class ShapesTab(ttk.Frame):
    """Esfera de pinchos: parámetros, vista previa y «Añadir al nivel» (en memoria)."""

    PREVIEW_SIZE = 300

    def __init__(self, app: ImporterApp):
        super().__init__(app.notebook, padding=12)
        self.app = app
        self.vars = {
            "x": tk.StringVar(value="345"), "y": tk.StringVar(value="645"),
            "radius": tk.StringVar(value="75"), "count": tk.StringVar(value="16"),
            "phase": tk.StringVar(value="0"),
        }
        self.center_block = tk.BooleanVar(value=True)

        form = ttk.Frame(self)
        form.pack(side="left", fill="y", anchor="n")
        ttk.Label(form, text="Esfera de pinchos", font=(app.fonts["family"], 14, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(form, text="Pinchos en círculo apuntando hacia fuera (giro verificado en GD 2.2).",
                  style="Muted.TLabel").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))

        ttk.Label(form, text="Nivel:").grid(row=2, column=0, sticky="w")
        self.target = ttk.Combobox(form, state="readonly", width=34)
        self.target.grid(row=2, column=1, columnspan=2, sticky="we", padx=(6, 0))
        app.target_widgets.append(self.target)

        fields = (("Centro x:", "x"), ("Centro y:", "y"), ("Radio:", "radius"),
                  ("Pinchos:", "count"), ("Giro inicial (°):", "phase"))
        for row, (label, key) in enumerate(fields, start=3):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Entry(form, textvariable=self.vars[key], width=10).grid(row=row, column=1, sticky="w", padx=(6, 0))
            self.vars[key].trace_add("write", lambda *_: self.redraw())
        ttk.Button(form, text="Buscar hueco libre", command=self.find_spot).grid(row=3, column=2, rowspan=2,
                                                                                sticky="w", padx=8)
        ttk.Button(form, text="Usar radio recomendado", command=self.use_recommended).grid(row=5, column=2,
                                                                                         sticky="w", padx=8)
        ttk.Checkbutton(form, text="Bloque en el centro", variable=self.center_block,
                        command=self.redraw).grid(row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self.info = ttk.Label(form, text="", wraplength=380, justify="left")
        self.info.grid(row=9, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Button(form, text="Añadir al nivel", style="Accent.TButton", command=self.add_to_level).grid(
            row=10, column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Label(form, text=(
            "Se añade en memoria. Después, en «Guardado»: «Guardar cambios como…» y «Sustituir original…» "
            "(con copia de seguridad)."), style="Muted.TLabel", wraplength=380, justify="left").grid(
            row=11, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self.canvas = tk.Canvas(self, width=self.PREVIEW_SIZE, height=self.PREVIEW_SIZE, highlightthickness=1,
                                highlightbackground=ui_theme.P["line"], background=ui_theme.P["input"])
        self.canvas.pack(side="left", anchor="n", padx=(24, 0))
        self.redraw()

    def shape(self) -> SpikeSphere:
        try:
            values = {key: float(var.get().replace(",", ".")) for key, var in self.vars.items()}
        except ValueError as exc:
            raise ValueError("Centro, radio, pinchos y giro deben ser números") from exc
        if values["count"] != int(values["count"]):
            raise ValueError("El número de pinchos debe ser entero")
        sphere = SpikeSphere(x=values["x"], y=values["y"], radius=values["radius"], count=int(values["count"]),
                             center_block=self.center_block.get(), phase=values["phase"])
        sphere.validate()
        return sphere

    def redraw(self):
        canvas = self.canvas
        canvas.delete("all")
        try:
            sphere = self.shape()
        except ValueError as error:
            self.info.configure(text=str(error), style="Error.TLabel")
            return
        size = self.PREVIEW_SIZE
        left, bottom, right, top = sphere.bounds()
        scale = (size - 30) / max(right - left, top - bottom)
        half = UNIT / 2

        def point(x, y):   # GD: y hacia arriba
            return size / 2 + (x - sphere.x) * scale, size / 2 - (y - sphere.y) * scale

        if sphere.center_block:
            x0, y0 = point(sphere.x - half, sphere.y + half)
            x1, y1 = point(sphere.x + half, sphere.y - half)
            canvas.create_rectangle(x0, y0, x1, y1, fill="#000000", outline="#ffffff")
        for x, y, rotation in sphere.spikes():
            a = math.radians(rotation)   # giro horario: vector «arriba» girado
            ux, uy = math.sin(a), math.cos(a)   # hacia donde apunta
            px, py = uy, -ux                    # a lo largo de la base
            tip = point(x + ux * half, y + uy * half)
            b1 = point(x - ux * half + px * half, y - uy * half + py * half)
            b2 = point(x - ux * half - px * half, y - uy * half - py * half)
            canvas.create_polygon(*tip, *b1, *b2, fill="#000000", outline="#ffffff")
        problems = sphere.warnings()
        lines = [f"{len(sphere.object_strings())} objetos · radio recomendado: {sphere.recommended_radius():g}"]
        lines += [f"⚠ {p}" for p in problems]
        self.info.configure(text="\n".join(lines), style="Warn.TLabel" if problems else "TLabel")

    def use_recommended(self):
        try:
            self.vars["radius"].set(f"{self.shape().recommended_radius():g}")
        except ValueError as error:
            messagebox.showerror("Formas", str(error), parent=self.app)

    def find_spot(self):
        ws = self.app.require_workspace()
        if not ws:
            return
        try:
            slot = self.slot()
            sphere = self.shape()
            existing = level_objects(ws.save.level(slot))
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Formas", str(error), parent=self.app)
            return
        x, y = free_spot(existing, sphere.radius)
        self.vars["x"].set(f"{x:g}")
        self.vars["y"].set(f"{y:g}")

    def slot(self) -> str:
        if not self.target.get():
            raise ValueError("Elige un nivel")
        return ImporterApp.slot_of(self.target.get())

    def add_to_level(self):
        ws = self.app.require_workspace()
        if not ws:
            return
        try:
            slot = self.slot()
            sphere = self.shape()
            objects = sphere.objects()
            plan = ws.plan_objects(objects, [o.index for o in objects], slot,
                                   ImportOptions(position_mode=POSITION_KEEP, include_dependencies=False))
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("Formas", str(error), parent=self.app)
            return
        plan.warnings.extend(sphere.warnings())
        name = ws.save.level(slot).name
        if confirm_plan(self.app, plan, name):
            ws.apply_objects(plan, slot)
            self.app.refresh_all()
            self.app.log(f"Esfera de pinchos ({sphere.count}, radio {sphere.radius:g}) en «{name}» "
                         f"centrada en ({sphere.x:g}, {sphere.y:g})")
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
        ), wraplength=820).pack(anchor="w")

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
    ImporterApp(autoload=True, check_updates=True).mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
