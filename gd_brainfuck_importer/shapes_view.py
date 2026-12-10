"""Página «Formas»: elige una forma, ajústala y añádela a tu nivel con un clic.

Está en los dos modos. Escribe directamente en el guardado con la misma seguridad que la
importación de programas (``quick_import``): copia validada, copia de seguridad y «Deshacer».
En el modo avanzado se ven además parámetros extra y la posición exacta.
"""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from . import ui_theme
from .object_importer import POSITION_KEEP, ImportOptions, level_objects
from .quick_import import QuickImporter
from .shapes import BLOCK, SHAPES, SPIKE, TEXT, UNIT, Generated, free_spot
from .ui_theme import Pressable

if TYPE_CHECKING:
    from .app import ImporterApp

TILE_COLUMNS = 3
PREVIEW_MIN_W, PREVIEW_H = 200, 250


class ShapesView(ttk.Frame):
    def __init__(self, app: "ImporterApp", parent):
        super().__init__(parent, style="Bg.TFrame")
        self.app = app
        self.theme = app.theme
        self.importer = QuickImporter(app)
        self.shape_key = "sphere"
        self.raw: dict[str, dict[str, tk.StringVar]] = {
            key: {p.key: tk.StringVar(value=str(p.default)) for p in shape.params} for key, shape in SHAPES.items()}
        for variables in self.raw.values():
            for var in variables.values():
                var.trace_add("write", lambda *_: self.refresh())
        self.auto_place = tk.BooleanVar(value=True)
        self.pos_x, self.pos_y = tk.StringVar(value="0"), tk.StringVar(value="0")
        for var in (self.pos_x, self.pos_y):
            var.trace_add("write", lambda *_: self.refresh())
        self.level_slots: dict[str, str] = {}
        self._max_x: dict[tuple[int, str], float | None] = {}
        self.generated: Generated | None = None
        self.added_slot: str | None = None

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, minsize=340)
        self.rowconfigure(0, weight=1)
        left = ttk.Frame(self, style="Bg.TFrame")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        side = ttk.Frame(self, style="Card.TFrame", padding=(24, 22))
        side.grid(row=0, column=1, sticky="nsew")

        # -- 1. Forma -----------------------------------------------------------
        card = ttk.Frame(left, style="Card.TFrame", padding=(20, 18))
        card.pack(fill="x", pady=(0, 14))
        ttk.Label(card, text="Elige una forma", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))
        tiles = ttk.Frame(card)
        tiles.pack(fill="x")
        self.tiles: dict[str, Pressable] = {}
        for i, (key, shape) in enumerate(SHAPES.items()):
            tile = Pressable(tiles, self.theme, "Tile", shape.title, command=lambda k=key: self.choose(k),
                             padding=(14, 7))
            tile.grid(row=i // TILE_COLUMNS, column=i % TILE_COLUMNS, sticky="nsew", padx=(0, 8), pady=(0, 8))
            self.tiles[key] = tile
        for column in range(TILE_COLUMNS):
            tiles.columnconfigure(column, weight=1, uniform="shapes")

        # -- 2. Ajustes y vista previa --------------------------------------------
        card = ttk.Frame(left, style="Card.TFrame", padding=(20, 18))
        card.pack(fill="both", expand=True)
        self.shape_title = ttk.Label(card, text="", style="CardTitle.TLabel")
        self.shape_title.grid(row=0, column=0, columnspan=2, sticky="w")
        self.shape_subtitle = ttk.Label(card, text="", style="CardMuted.TLabel")
        self.shape_subtitle.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 12))
        self.form = ttk.Frame(card)
        self.form.grid(row=2, column=0, sticky="nw")
        self.canvas = tk.Canvas(card, width=PREVIEW_MIN_W, height=120, highlightthickness=1,
                                highlightbackground=ui_theme.P["line"], background=ui_theme.P["input"])
        self.canvas.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(14, 0))
        self.canvas.bind("<Configure>", lambda _e: self.refresh())
        self.summary = ttk.Label(card, text="", style="CardMuted.TLabel", justify="left")
        self.summary.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        card.columnconfigure(1, weight=1)
        card.rowconfigure(3, weight=1)

        # -- Panel: dónde y botón ------------------------------------------------------
        ttk.Label(side, text="Añadir a tu nivel", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(side, text="Se coloca sola detrás de lo que ya hay.", style="CardMuted.TLabel").pack(
            anchor="w", pady=(2, 16))
        ttk.Label(side, text="NIVEL", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        self.level = ttk.Combobox(side, state="readonly", style="Big.TCombobox")
        self.level.pack(fill="x")
        self.level.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        self.place_box = ttk.Frame(side)
        self.place_box.pack(fill="x", pady=(14, 0))
        ttk.Checkbutton(self.place_box, text="Colocar automáticamente", variable=self.auto_place,
                        style="Switch.TCheckbutton", command=self.refresh).pack(anchor="w")
        self.coords = ttk.Frame(self.place_box)
        ttk.Label(self.coords, text="x:").pack(side="left")
        ttk.Entry(self.coords, textvariable=self.pos_x, width=8).pack(side="left", padx=(4, 12))
        ttk.Label(self.coords, text="y:").pack(side="left")
        ttk.Entry(self.coords, textvariable=self.pos_y, width=8).pack(side="left", padx=(4, 0))
        self.coords_note = ttk.Label(self.place_box, text="Esquina inferior izquierda de la forma; el suelo es y = 0.",
                                     style="CardMuted.TLabel", wraplength=280, justify="left")
        self.where = ttk.Label(side, text="", style="CardMuted.TLabel", wraplength=280, justify="left")
        self.where.pack(anchor="w", pady=(12, 0))
        self.warning = ttk.Label(side, text="", style="Warn.TLabel", wraplength=280, justify="left")
        self.warning.pack(anchor="w", pady=(8, 0))

        bottom = ttk.Frame(side)
        bottom.pack(side="bottom", fill="x")
        self.result = ttk.Frame(bottom, style="OkBox.TFrame", padding=(14, 12))
        self.result_text = tk.StringVar()
        self.result_label = ttk.Label(self.result, textvariable=self.result_text, style="OkBox.TLabel",
                                      wraplength=260, justify="left")
        self.result_label.pack(fill="x")
        self.undo_button = ttk.Button(self.result, text="Deshacer", command=self.undo)
        self.add_button = ttk.Button(bottom, text="Añadir a Geometry Dash", style="Accent.TButton",
                                     command=self.add)
        self.add_button.pack(fill="x", side="bottom")
        self.hint = ttk.Label(bottom, text="", style="CardMuted.TLabel", anchor="center", justify="center",
                              wraplength=280)
        self.hint.pack(fill="x", side="bottom", pady=(0, 10))

        self.choose(self.shape_key)
        self.update_levels()

    # ------------------------------------------------------------------
    @property
    def shape(self):
        return SHAPES[self.shape_key]

    def choose(self, key: str):
        self.shape_key = key
        for name, tile in self.tiles.items():
            tile.set_selected(name == key)
        self.build_form()
        self.refresh()

    def build_form(self):
        for child in self.form.winfo_children():
            child.destroy()
        self.shape_title.configure(text=self.shape.title)
        self.shape_subtitle.configure(text=self.shape.subtitle + ".")
        advanced = self.app.advanced.get()
        row = 0
        for param in self.shape.params:
            if param.advanced and not advanced:
                continue
            ttk.Label(self.form, text=param.label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 10))
            var = self.raw[self.shape_key][param.key]
            if param.kind == "choice":
                widget = ttk.Combobox(self.form, state="readonly", values=list(param.choices), textvariable=var,
                                      width=18)
            else:
                widget = ttk.Entry(self.form, textvariable=var, width=20 if param.kind == "text" else 8)
            widget.grid(row=row, column=1, sticky="w", pady=4)
            row += 1
        reset = ttk.Button(self.form, text="Valores iniciales", command=self.reset)
        reset.grid(row=row, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def reset(self):
        for param in self.shape.params:
            self.raw[self.shape_key][param.key].set(str(param.default))

    def on_mode(self):
        self.build_form()
        self.refresh()

    # -- niveles ------------------------------------------------------------------
    def update_levels(self):
        """Copia la lista de niveles del modo sencillo (ya sabe cuáles se pueden leer)."""
        simple = getattr(self.app, "simple", None)
        if simple is None:
            return
        previous = self.selected_slot()
        self.level_slots = dict(simple.level_slots)
        self.level["values"] = list(self.level_slots)
        by_slot = {slot: label for label, slot in self.level_slots.items()}
        wanted = previous or simple.selected_slot()
        self.level.set(by_slot.get(wanted, ""))
        self._max_x.clear()
        self.refresh()

    def selected_slot(self) -> str | None:
        return self.level_slots.get(self.level.get())

    def select_slot(self, slot: str):
        for label, value in self.level_slots.items():
            if value == slot:
                self.level.set(label)
        self.refresh()

    def _level_max_x(self, slot: str) -> float | None:
        """x del objeto más a la derecha; None si el nivel no se puede leer. Se guarda en caché."""
        ws = self.app.ws
        key = (id(ws), slot)
        if key not in self._max_x:
            try:
                objects = level_objects(ws.save.level(slot))
                xs = [float(o.x) for o in objects if o.x is not None]
                self._max_x[key] = max(xs) if xs else -math.inf
            except Exception:  # noqa: BLE001
                self._max_x[key] = None
        return self._max_x[key]

    def placement(self, slot: str | None) -> tuple[float, float] | None:
        if not self.auto_place.get():
            try:
                return float(self.pos_x.get().replace(",", ".")), float(self.pos_y.get().replace(",", "."))
            except ValueError as exc:
                raise ValueError("La posición x, y debe ser un número") from exc
        if slot is None or self.app.ws is None:
            return None
        right = self._level_max_x(slot)
        if right is None:
            raise ValueError("No puedo leer los objetos de este nivel, así que no añado nada en él. Elige otro.")
        fake = [] if right == -math.inf else [_At(right)]
        return free_spot(fake, self.shape)

    # -- vista previa y estado ----------------------------------------------------------
    def refresh(self):
        advanced = self.app.advanced.get()
        if advanced:
            self.place_box.pack(fill="x", pady=(14, 0), after=self.level)
        else:
            self.place_box.pack_forget()
            self.auto_place.set(True)
        if self.auto_place.get():
            self.coords.pack_forget()
            self.coords_note.pack_forget()
        else:
            self.coords.pack(anchor="w", pady=(10, 0))
            self.coords_note.pack(anchor="w", pady=(4, 0))

        slot = self.selected_slot()
        self.generated, error, where = None, None, ""
        raw = {k: v.get() for k, v in self.raw[self.shape_key].items()}
        try:
            local = self.shape.generate(raw)
        except ValueError as exc:
            local, error = None, str(exc)
            self.canvas.delete("all")
            self.summary.configure(text="")
        if local is not None:
            self.draw(local)
            self.summary.configure(text=" · ".join(f"{n} {name}" for name, n in local.counts().items()))
            try:
                spot = self.placement(slot)
                if spot is not None:
                    self.generated = self.shape.generate(raw, *spot)
                    left, bottom, _r, _t = self.generated.bounds()
                    where = f"Irá en x = {left:g}, y = {bottom:g}" + (" (en el suelo)" if bottom == 0 else "") + "."
            except ValueError as exc:
                error = str(exc)
        self.where.configure(text=where)
        warnings = [error] if error else (self.generated.warnings() if self.generated else [])
        self.warning.configure(text="\n".join(f"⚠ {w}" for w in warnings),
                               style="Error.TLabel" if error else "Warn.TLabel")

        ws = self.app.ws
        missing = [text for ok, text in ((ws, "tu guardado"), (slot, "un nivel")) if not ok]
        ready = not missing and not error and self.generated is not None and not self.app.busy
        self.add_button.state(["!disabled"] if ready else ["disabled"])
        if not ws:
            self.hint.configure(text="Primero carga tu guardado en «Importar un programa».")
        elif missing:
            self.hint.configure(text="Elige el nivel donde añadirla.")
        elif self.app.busy:
            self.hint.configure(text="Un momento…")
        else:
            self.hint.configure(text="Antes se guarda una copia de seguridad; podrás deshacerlo.")

    def draw(self, generated: Generated):
        canvas = self.canvas
        canvas.delete("all")
        width = canvas.winfo_width() if canvas.winfo_width() > 1 else PREVIEW_MIN_W
        height = canvas.winfo_height() if canvas.winfo_height() > 1 else PREVIEW_H
        width, height = max(width, 60), max(height, 60)
        left, bottom, right, top = generated.bounds()
        pad = 18
        scale = min((width - 2 * pad) / (right - left), (height - 2 * pad) / (top - bottom), 1.6)
        ox = (width - (right - left) * scale) / 2
        oy = (height + (top - bottom) * scale) / 2

        def point(x, y):
            return ox + (x - left) * scale, oy - (y - bottom) * scale

        half = UNIT / 2
        if self.shape.ground:
            y_floor = point(0, bottom)[1]
            canvas.create_line(0, y_floor, width, y_floor, fill=ui_theme.P["purple"], width=1)
        for piece in generated.pieces:
            if piece.object_id == BLOCK:
                x0, y0 = point(piece.x - half, piece.y + half)
                x1, y1 = point(piece.x + half, piece.y - half)
                canvas.create_rectangle(x0, y0, x1, y1, fill="#000000", outline="#ffffff")
            elif piece.object_id == SPIKE:
                a = math.radians(piece.rotation)
                ux, uy = math.sin(a), math.cos(a)     # hacia donde apunta (giro horario)
                px, py = uy, -ux
                tip = point(piece.x + ux * half, piece.y + uy * half)
                b1 = point(piece.x - ux * half + px * half, piece.y - uy * half + py * half)
                b2 = point(piece.x - ux * half - px * half, piece.y - uy * half - py * half)
                canvas.create_polygon(*tip, *b1, *b2, fill="#000000", outline="#ffffff")
            elif piece.object_id == TEXT:
                size = max(8, int(UNIT * scale * 0.7))
                canvas.create_text(*point(piece.x, piece.y), text=piece.text, fill="#ffffff",
                                   font=(self.theme.display, size, "bold"))

    # -- añadir y deshacer -------------------------------------------------------------
    def add(self):
        self.refresh()
        slot, generated = self.selected_slot(), self.generated
        if not (slot and generated):
            return
        objects = generated.objects()
        title = generated.shape.title

        def done(name):
            self.added_slot = slot
            self.show_result(f"✓ Listo: «{title}» está en «{name}». Ábrelo en el editor de Geometry Dash; "
                             "está detrás de lo que ya había.", undo=True)

        def failed(message):
            self.show_result(message, ok=False)

        self.importer.run(slot, objects, ImportOptions(position_mode=POSITION_KEEP, include_dependencies=False),
                          f"«{title}»", done, failed)

    def undo(self):
        self.importer.undo(lambda: self.show_result("Deshecho: tu guardado está como antes."))

    def show_result(self, text: str, ok: bool = True, undo: bool = False):
        self.result.configure(style="OkBox.TFrame" if ok else "ErrorBox.TFrame")
        self.result_label.configure(style="OkBox.TLabel" if ok else "ErrorBox.TLabel")
        self.result_text.set(text)
        self.result.pack(fill="x", side="bottom", pady=(14, 0))
        if undo:
            self.undo_button.pack(anchor="e", pady=(10, 0))
        else:
            self.undo_button.pack_forget()


class _At:
    """Objeto mínimo con solo ``x`` para ``free_spot``."""

    def __init__(self, x: float):
        self.x = x
