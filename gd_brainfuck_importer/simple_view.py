"""Modo sencillo: importar un programa de gd-brainfuck-web en tres pasos.

1. Tu guardado (se busca solo).  2. Tu programa (JSON).  3. El nivel.
Un botón hace el resto, con la misma seguridad que el modo avanzado: copia
validada, copia de seguridad del original y sustitución verificada. Se puede
deshacer con otro botón.
"""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING

from .bf_proposal import counter_cells
from .object_importer import POSITION_AFTER_LAST, POSITION_KEEP, ImportOptions
from .safe_io import sha256_file
from .user_paths import gd_running, validated_dir
from .workspace import brainfuck_conversion, brainfuck_objects, load_brainfuck_document

if TYPE_CHECKING:
    from .app import ImporterApp

WEB_URL = "https://ha4x.github.io/gd-brainfuck-triggers/"
COLUMN_WIDTH = 760


class SimpleView(ttk.Frame):
    def __init__(self, app: "ImporterApp"):
        super().__init__(app)
        self.app = app
        self.level_counts: dict[str, int | None] = {}
        self.level_slots: dict[str, str] = {}
        self.last_backup = None
        self.imported_slot: str | None = None   # nivel donde se acaba de importar
        self.counting = False
        self._counted = None   # guardado cuyos niveles ya se han contado

        self.column = ttk.Frame(self)
        self.column.pack(fill="both", expand=True, pady=(18, 12))
        self.bind("<Configure>", self._center)

        # -- 1. Guardado -------------------------------------------------------
        body, self.badge_save, actions = self._card("1", "Tu guardado de Geometry Dash")
        self.save_text = tk.StringVar(value="Buscando tu guardado…")
        self.save_label = ttk.Label(body, textvariable=self.save_text, style="CardMuted.TLabel",
                                    wraplength=560, justify="left")
        self.save_label.pack(anchor="w")
        ttk.Button(actions, text="Recargar", command=self.reload).pack(side="right", padx=(6, 0))
        ttk.Button(actions, text="Elegir…", command=self.choose_save).pack(side="right")

        # -- 2. Programa --------------------------------------------------------
        body, self.badge_program, actions = self._card("2", "Tu programa")
        self.program_text = tk.StringVar(value="Abre el JSON que descargas en gd-brainfuck-web al pulsar «Compilar».")
        self.program_label = ttk.Label(body, textvariable=self.program_text, style="CardMuted.TLabel",
                                       wraplength=560, justify="left")
        self.program_label.pack(anchor="w")
        ttk.Button(actions, text="Pegar", command=self.paste_program).pack(side="right", padx=(6, 0))
        ttk.Button(actions, text="Abrir…", command=self.open_program).pack(side="right")

        # -- 3. Nivel -----------------------------------------------------------
        body, self.badge_level, _ = self._card("3", "El nivel donde va el programa")
        self.level = ttk.Combobox(body, state="readonly", style="Big.TCombobox", width=48)
        self.level.pack(anchor="w", fill="x")
        self.level.bind("<<ComboboxSelected>>", lambda _e: self.update_state())
        self.level_text = tk.StringVar(value="")
        self.level_label = ttk.Label(body, textvariable=self.level_text, style="CardMuted.TLabel",
                                     wraplength=600, justify="left")
        self.level_label.pack(anchor="w", pady=(6, 0))
        self.counters = tk.BooleanVar(value=True)
        ttk.Checkbutton(body, text="Mostrar el valor de cada variable en el nivel (contadores)",
                        variable=self.counters, style="Card.TCheckbutton").pack(anchor="w", pady=(8, 0))

        # -- Botón principal y resultado ----------------------------------------------
        bottom = ttk.Frame(self.column)
        bottom.pack(fill="x", pady=(14, 0))
        self.import_button = ttk.Button(bottom, text="Importar en Geometry Dash", style="Accent.TButton",
                                        command=self.do_import)
        self.import_button.pack(fill="x")
        self.hint = ttk.Label(bottom, text="", style="Muted.TLabel", anchor="center", justify="center")
        self.hint.pack(fill="x", pady=(6, 0))

        self.result = ttk.Frame(self.column, style="OkBox.TFrame")
        self.result_text = tk.StringVar()
        self.result_label = ttk.Label(self.result, textvariable=self.result_text, style="OkBox.TLabel",
                                      wraplength=600, justify="left")
        self.result_label.pack(side="left", fill="x", expand=True)
        self.undo_button = ttk.Button(self.result, text="Deshacer", command=self.undo)
        self.update_state()

    # ------------------------------------------------------------------
    def _card(self, number: str, title: str):
        card = ttk.Frame(self.column, style="Card.TFrame", padding=(16, 14))
        card.pack(fill="x", pady=(0, 10))
        badge = ttk.Label(card, text=number, style="Badge.TLabel", width=2)
        badge.grid(row=0, column=0, sticky="nw", padx=(0, 14), pady=(1, 0))
        ttk.Label(card, text=title, style="CardTitle.TLabel").grid(row=0, column=1, sticky="w")
        actions = ttk.Frame(card, style="Plain.TFrame")
        actions.grid(row=0, column=2, rowspan=2, sticky="ne")
        body = ttk.Frame(card, style="Plain.TFrame")
        body.grid(row=1, column=1, sticky="we", pady=(4, 0))
        card.columnconfigure(1, weight=1)
        return body, badge, actions

    def _center(self, event):
        side = max(20, (event.width - COLUMN_WIDTH) // 2)
        self.column.pack_configure(padx=side)

    @staticmethod
    def _mark(badge: ttk.Label, done: bool, number: str):
        badge.configure(text="✓" if done else number, style="BadgeDone.TLabel" if done else "Badge.TLabel")

    def selected_slot(self) -> str | None:
        return self.level_slots.get(self.level.get())

    def update_state(self):
        ws, data, slot = self.app.ws, self.app.data, self.selected_slot()
        self._mark(self.badge_save, ws is not None, "1")
        self._mark(self.badge_program, data is not None, "2")
        self._mark(self.badge_level, slot is not None, "3")

        count = self.level_counts.get(slot) if slot else None
        if not ws:
            self.level_text.set("Primero carga tu guardado.")
            self.level_label.configure(style="CardMuted.TLabel")
        elif self.counting:
            self.level_text.set("Mirando qué niveles están vacíos…")
            self.level_label.configure(style="CardMuted.TLabel")
        elif slot and slot == self.imported_slot:
            self.level_text.set("✓ Aquí está el programa que acabas de importar.")
            self.level_label.configure(style="Ok.TLabel")
        elif slot and count == 0:
            self.level_text.set("✓ Nivel vacío: perfecto para el programa.")
            self.level_label.configure(style="Ok.TLabel")
        elif slot and count:
            self.level_text.set(f"Este nivel ya tiene {count} objeto(s): el programa se añade detrás. "
                                "Lo más seguro es usar un nivel vacío.")
            self.level_label.configure(style="Warn.TLabel")
        elif slot and slot in self.level_counts and count is None:
            self.level_text.set("No puedo leer los objetos de este nivel, así que no importo en él. Elige otro.")
            self.level_label.configure(style="Error.TLabel")
        elif ws and not any(n == 0 for n in self.level_counts.values()):
            self.level_text.set("No tienes ningún nivel vacío. En Geometry Dash crea un nivel nuevo, sal del "
                                "editor guardando, cierra el juego y pulsa «Recargar».")
            self.level_label.configure(style="Warn.TLabel")
        else:
            self.level_text.set("")

        missing = [text for ok, text in ((ws, "tu guardado"), (data, "un programa"), (slot, "un nivel"))
                   if not ok]
        unreadable = bool(slot) and slot in self.level_counts and self.level_counts[slot] is None
        ready = not missing and not self.app.busy and not self.counting and not unreadable
        self.import_button.state(["!disabled"] if ready else ["disabled"])
        if missing:
            listed = missing[0] if len(missing) == 1 else ", ".join(missing[:-1]) + " y " + missing[-1]
            self.hint.configure(text=f"Falta elegir {listed}.")
        else:
            self.hint.configure(text="Cierra Geometry Dash antes de importar. Se guarda una copia de seguridad "
                                     "y podrás deshacerlo.")

    def show_result(self, text: str, ok: bool = True, undo: bool = False):
        self.result.configure(style="OkBox.TFrame" if ok else "ErrorBox.TFrame")
        self.result_label.configure(style="OkBox.TLabel" if ok else "ErrorBox.TLabel")
        self.result_text.set(text)
        self.result.pack(fill="x", pady=(14, 0))
        if undo:
            self.undo_button.pack(side="right", padx=10)
        else:
            self.undo_button.pack_forget()

    def hide_result(self):
        self.result.pack_forget()

    # -- 1. Guardado ------------------------------------------------------------
    def no_save_found(self):
        self.save_text.set("No he encontrado tu guardado. Pulsa «Elegir…» y busca el archivo CCLocalLevels.dat "
                           "(en Windows está en %LOCALAPPDATA%\\GeometryDash).")
        self.save_label.configure(style="Warn.TLabel")

    def choose_save(self):
        path = filedialog.askopenfilename(title="Elige tu CCLocalLevels.dat",
                                          filetypes=[("Guardado de Geometry Dash", "CCLocalLevels*.dat"),
                                                     ("Todos los archivos", "*")])
        if path:
            self.hide_result()
            self.app.open_target(path)

    def reload(self):
        if self.app.ws:
            self.hide_result()
            self.app.open_target(self.app.ws.path)
        else:
            self.choose_save()

    def on_workspace(self):
        """Llamado cuando se abre o recarga el guardado."""
        ws = self.app.ws
        if ws is None:
            return
        if ws is self._counted:   # mismo guardado (p. ej., cambio en el modo avanzado)
            self._fill_levels()
            self.update_state()
            return
        self._counted = ws
        levels = ws.save.levels()
        self.save_text.set(f"{len(levels)} niveles · {ws.path.name}\n{ws.path.parent}")
        self.save_label.configure(style="CardMuted.TLabel")
        self.level_counts = {}
        self._fill_levels()
        self.counting = True
        self.update_state()

        def work():
            counts: dict[str, int | None] = {}
            for entry in levels:
                # Solo cuenta como vacío un nivel con datos legibles y 0 objetos: uno sin
                # datos de objetos (k4) puede ser un nivel de verdad que no se ve aquí.
                try:
                    counts[entry.slot] = len(entry.content().objects) if entry.has_data else None
                except Exception:  # noqa: BLE001
                    counts[entry.slot] = None
            return counts

        def done(counts):
            self.counting = False
            if self.app.ws is ws:
                self.level_counts = counts
                self._fill_levels(prefer_empty=True)
            self.update_state()

        def failed(_error):
            self.counting = False
            self.update_state()

        self.app.run_task("Mirando los niveles", work, done, on_error=failed)

    def _fill_levels(self, prefer_empty: bool = False):
        ws = self.app.ws
        previous = self.selected_slot()
        self.level_slots = {}
        labels = []
        for entry in ws.save.levels():
            count = self.level_counts.get(entry.slot, -1)
            detail = {0: "vacío", None: "no se puede leer", -1: ""}.get(count, f"{count} objetos")
            if count == 1:
                detail = "1 objeto"
            label = f"{entry.name or '(sin nombre)'}" + (f"   ·   {detail}" if detail else "")
            if label in self.level_slots:
                label += f"   ({entry.slot})"
            self.level_slots[label] = entry.slot
            labels.append(label)
        self.level["values"] = labels
        by_slot = {slot: label for label, slot in self.level_slots.items()}
        if previous in by_slot:
            self.level.set(by_slot[previous])
        elif prefer_empty:
            empty = [label for label in labels if self.level_counts.get(self.level_slots[label]) == 0]
            self.level.set(empty[0] if empty else "")
        else:
            self.level.set("")

    # -- 2. Programa --------------------------------------------------------------
    def open_program(self):
        path = filedialog.askopenfilename(title="Elige tu programa (JSON de gd-brainfuck-web)",
                                          filetypes=[("Programa de gd-brainfuck-web", "*.json"),
                                                     ("Todos los archivos", "*")])
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except OSError as error:
            messagebox.showerror("No se puede abrir", str(error), parent=self.app)
            return
        self.set_program(text, Path(path).name)

    def paste_program(self):
        try:
            text = self.app.clipboard_get()
        except tk.TclError:
            messagebox.showinfo("Portapapeles vacío",
                                "Copia primero el JSON del programa (en gd-brainfuck-web) y vuelve a pulsar «Pegar».",
                                parent=self.app)
            return
        self.set_program(text, "pegado del portapapeles")

    def set_program(self, text: str, name: str) -> bool:
        try:
            document = load_brainfuck_document(text=text)
            brainfuck_conversion(document)  # avisa ahora si no se puede traducir
        except Exception as error:  # noqa: BLE001 — se explica al usuario
            messagebox.showerror("Ese programa no se puede usar", (
                f"{error}\n\nComprueba que es el JSON que descarga gd-brainfuck-web al pulsar «Compilar»."
            ), parent=self.app)
            return False
        self.app.tab_bf.load_data(text)
        self.imported_slot = None
        names = [label for _item, label in counter_cells(document)]
        shown = ", ".join(names[:8]) + ("…" if len(names) > 8 else "")
        self.program_text.set(f"{name}\n{len(document['triggers'])} triggers"
                              + (f" · variables: {shown}" if names else ""))
        self.program_label.configure(style="CardMuted.TLabel")
        self.hide_result()
        self.update_state()
        return True

    # -- Importar -------------------------------------------------------------------
    def do_import(self):
        ws, data, slot = self.app.ws, self.app.data, self.selected_slot()
        if not (ws and data and slot) or self.app.busy or self.counting:
            return
        if self.level_counts.get(slot, -1) is None:
            return
        running = gd_running()
        if running:
            messagebox.showwarning("Cierra Geometry Dash", (
                "Geometry Dash está abierto. Si estás en el editor, sal guardando; después cierra el juego "
                "y vuelve a pulsar «Importar»."
            ), parent=self.app)
            return
        try:
            if sha256_file(ws.path) != ws.original_sha256:
                messagebox.showinfo("Tu guardado ha cambiado", (
                    "Geometry Dash ha guardado desde que lo cargué. Lo vuelvo a cargar: "
                    "pulsa «Importar» otra vez cuando termine."
                ), parent=self.app)
                self.app.open_target(ws.path)
                return
            objects = brainfuck_objects(data, counters=self.counters.get())
            empty = self.level_counts.get(slot) == 0
            options = ImportOptions(position_mode=POSITION_KEEP if empty else POSITION_AFTER_LAST,
                                    include_dependencies=False)
            plan = ws.plan_objects(objects, [o.index for o in objects], slot, options)
        except Exception as error:  # noqa: BLE001
            messagebox.showerror("No se puede importar", str(error), parent=self.app)
            return

        name = ws.save.level(slot).name
        lines = [f"Se añadirán {plan.count} objetos al nivel «{name}».", "",
                 "Antes se guarda una copia de seguridad de tu guardado; podrás deshacerlo con un clic."]
        if plan.warnings:
            lines += ["", "Avisos:"] + [f"• {w}" for w in plan.warnings[:8]]
            if len(plan.warnings) > 8:
                lines.append(f"… y {len(plan.warnings) - 8} más")
        if running is None:
            lines += ["", "Asegúrate de que Geometry Dash está cerrado."]
        lines += ["", "¿Importar?"]
        if not messagebox.askyesno("Importar en Geometry Dash", "\n".join(lines), parent=self.app):
            return

        ws.apply_objects(plan, slot)
        folder = self.app.backup_dir.get()
        copy = validated_dir() / f"CCLocalLevels-{datetime.now():%Y%m%d-%H%M%S}.dat"

        def work():
            copy.parent.mkdir(parents=True, exist_ok=True)
            result = ws.save_copy(copy)
            return ws.replace_original(result.path, folder, confirmed=True)

        def done(backup):
            self.last_backup = backup
            self.imported_slot = slot
            self.show_result(
                f"✓ Listo: el programa está en «{name}».\n"
                "Abre Geometry Dash y juega el nivel: el programa empieza al pasar por el principio.",
                undo=True)
            self.app.open_target(ws.path)

        def failed(error):
            self.show_result(f"No se ha importado: {error}\nTu guardado no ha cambiado.", ok=False)
            self.app.open_target(ws.path)  # descarta el cambio en memoria

        self.app.run_task("Importando", work, done, on_error=failed)

    def undo(self):
        ws, backup = self.app.ws, self.last_backup
        if not (ws and backup) or self.app.busy:
            return
        if gd_running():
            messagebox.showwarning("Cierra Geometry Dash", "Cierra Geometry Dash y vuelve a pulsar «Deshacer».",
                                   parent=self.app)
            return
        if not messagebox.askyesno("Deshacer la importación", (
            "Tu guardado volverá a estar exactamente como antes de importar. Si has jugado o editado "
            "en Geometry Dash después, esos cambios también se pierden.\n\n¿Deshacer?"
        ), parent=self.app):
            return
        folder = self.app.backup_dir.get()

        def done(_previous):
            self.last_backup = None
            self.imported_slot = None
            self.show_result("Deshecho: tu guardado está como antes de importar.")
            self.app.open_target(ws.path)

        self.app.run_task("Deshaciendo", lambda: ws.restore(backup, folder), done)
