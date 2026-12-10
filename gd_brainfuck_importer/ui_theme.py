"""Tema visual de la interfaz: ttk «clam» con colores planos y tipografía clara.

Solo usa la biblioteca estándar. Se aplica una vez, antes de crear los widgets.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

COLORS = {
    "bg": "#f3f4f9",
    "card": "#ffffff",
    "border": "#e1e4ee",
    "text": "#1d2130",
    "muted": "#667085",
    "accent": "#5145cd",
    "accent_hover": "#4338b8",
    "accent_soft": "#ecebfd",
    "button": "#f6f7fb",
    "button_hover": "#eceef6",
    "disabled": "#c9cbdb",
    "ok": "#11784a",
    "ok_bg": "#e6f5ed",
    "warn": "#8a5300",
    "warn_bg": "#fff3dc",
    "error": "#b42318",
    "error_bg": "#fdebe9",
}


def _family(candidates: tuple[str, ...], fallback: str) -> str:
    available = set(tkfont.families())
    return next((name for name in candidates if name in available), fallback)


def apply(root: tk.Tk) -> dict[str, str]:
    c = COLORS
    style = ttk.Style(root)
    style.theme_use("clam")

    default = tkfont.nametofont("TkDefaultFont")
    family = _family(("Segoe UI", "Inter", "Cantarell", "Ubuntu", "Noto Sans", "DejaVu Sans"),
                     default.actual("family"))
    mono = _family(("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Liberation Mono"), "TkFixedFont")
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        tkfont.nametofont(name).configure(family=family, size=10)
    fonts = {"family": family, "mono": mono}

    root.configure(background=c["bg"])
    root.option_add("*Text.background", c["card"])
    root.option_add("*Text.foreground", c["text"])
    root.option_add("*Text.relief", "flat")
    root.option_add("*Text.borderWidth", 0)
    root.option_add("*Text.highlightThickness", 1)
    root.option_add("*Text.highlightBackground", c["border"])
    root.option_add("*Text.highlightColor", c["accent"])
    root.option_add("*Text.selectBackground", c["accent_soft"])
    root.option_add("*Text.selectForeground", c["text"])
    root.option_add("*Text.padX", 8)
    root.option_add("*Text.padY", 6)
    root.option_add("*TCombobox*Listbox.background", c["card"])
    root.option_add("*TCombobox*Listbox.foreground", c["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", (family, 10))

    flat = {"lightcolor": c["border"], "darkcolor": c["border"], "bordercolor": c["border"]}
    style.configure(".", background=c["bg"], foreground=c["text"], font=(family, 10),
                    focuscolor=c["accent"], troughcolor=c["border"], selectbackground=c["accent_soft"],
                    selectforeground=c["text"], insertcolor=c["text"], **flat)

    # Contenedores
    style.configure("TFrame", background=c["bg"])
    style.configure("Card.TFrame", background=c["card"], relief="solid", borderwidth=1)
    style.configure("Plain.TFrame", background=c["card"])
    style.configure("Header.TFrame", background=c["card"])
    style.configure("TLabelframe", background=c["bg"], relief="solid", borderwidth=1, **flat)
    style.configure("TLabelframe.Label", background=c["bg"], foreground=c["text"], font=(family, 10, "bold"))
    style.configure("TPanedwindow", background=c["bg"])

    # Textos
    style.configure("TLabel", background=c["bg"], foreground=c["text"])
    style.configure("Muted.TLabel", foreground=c["muted"])
    style.configure("Card.TLabel", background=c["card"])
    style.configure("CardMuted.TLabel", background=c["card"], foreground=c["muted"])
    style.configure("CardTitle.TLabel", background=c["card"], font=(family, 12, "bold"))
    style.configure("HeaderTitle.TLabel", background=c["card"], font=(family, 15, "bold"))
    style.configure("HeaderMuted.TLabel", background=c["card"], foreground=c["muted"])
    style.configure("Badge.TLabel", background=c["accent"], foreground="#ffffff",
                    font=(family, 11, "bold"), padding=(9, 2), anchor="center")
    style.configure("BadgeDone.TLabel", background=c["ok"], foreground="#ffffff",
                    font=(family, 11, "bold"), padding=(9, 2), anchor="center")
    for kind in ("ok", "warn", "error"):
        name = kind.capitalize()
        style.configure(f"{name}.TLabel", background=c["card"], foreground=c[kind])
        style.configure(f"{name}Box.TLabel", background=c[f"{kind}_bg"], foreground=c[kind],
                        padding=(12, 10), font=(family, 10))
    style.configure("OkBox.TFrame", background=c["ok_bg"])
    style.configure("ErrorBox.TFrame", background=c["error_bg"])

    # Botones
    style.configure("TButton", background=c["button"], foreground=c["text"], padding=(14, 6),
                    relief="flat", borderwidth=1, **flat)
    style.map("TButton",
              background=[("disabled", c["button"]), ("pressed", c["border"]), ("active", c["button_hover"])],
              foreground=[("disabled", c["disabled"])])
    style.configure("Accent.TButton", background=c["accent"], foreground="#ffffff",
                    font=(family, 11, "bold"), padding=(22, 11), borderwidth=0,
                    lightcolor=c["accent"], darkcolor=c["accent"], bordercolor=c["accent"])
    style.map("Accent.TButton",
              background=[("disabled", c["disabled"]), ("pressed", c["accent_hover"]), ("active", c["accent_hover"])],
              foreground=[("disabled", "#ffffff")],
              lightcolor=[("disabled", c["disabled"])], darkcolor=[("disabled", c["disabled"])],
              bordercolor=[("disabled", c["disabled"])])
    style.configure("Link.TButton", background=c["card"], foreground=c["accent"], padding=(4, 2),
                    borderwidth=0, lightcolor=c["card"], darkcolor=c["card"], bordercolor=c["card"])
    style.map("Link.TButton", background=[("active", c["card"])], foreground=[("active", c["accent_hover"])])

    # Casillas
    for name, bg in (("TCheckbutton", c["bg"]), ("Card.TCheckbutton", c["card"]),
                     ("Switch.TCheckbutton", c["card"]), ("TRadiobutton", c["bg"])):
        style.configure(name, background=bg, foreground=c["text"], indicatorbackground=c["card"],
                        indicatorforeground=c["accent"], indicatormargin=(0, 0, 8, 0), indicatorsize=14,
                        upperbordercolor=c["muted"], lowerbordercolor=c["muted"])
        style.map(name, background=[("active", bg)],
                  indicatorbackground=[("selected", c["accent"]), ("active", c["accent_soft"])],
                  indicatorforeground=[("selected", "#ffffff")])
    style.configure("Switch.TCheckbutton", font=(family, 10, "bold"))

    # Campos
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(name, fieldbackground=c["card"], foreground=c["text"], padding=(7, 5),
                        arrowcolor=c["muted"], **flat)
        style.map(name, bordercolor=[("focus", c["accent"])], lightcolor=[("focus", c["accent"])])
    style.map("TCombobox", fieldbackground=[("readonly", c["card"])],
              selectbackground=[("readonly", c["card"])], selectforeground=[("readonly", c["text"])],
              background=[("readonly", c["button"]), ("active", c["button_hover"])])
    style.configure("Big.TCombobox", padding=(9, 7))

    # Pestañas, tablas, barras
    style.configure("TNotebook", background=c["bg"], borderwidth=0, tabmargins=(0, 4, 0, 0))
    style.configure("TNotebook.Tab", background=c["bg"], foreground=c["muted"], padding=(14, 7), borderwidth=0,
                    lightcolor=c["bg"], darkcolor=c["bg"], bordercolor=c["bg"])
    style.map("TNotebook.Tab", background=[("selected", c["card"]), ("active", c["button_hover"])],
              foreground=[("selected", c["accent"])],
              lightcolor=[("selected", c["card"])], bordercolor=[("selected", c["border"])])
    style.configure("Treeview", background=c["card"], fieldbackground=c["card"], foreground=c["text"],
                    rowheight=26, borderwidth=1, **flat)
    style.map("Treeview", background=[("selected", c["accent_soft"])], foreground=[("selected", c["text"])])
    style.configure("Treeview.Heading", background=c["button"], foreground=c["muted"],
                    font=(family, 10, "bold"), relief="flat", padding=(6, 5), **flat)
    style.map("Treeview.Heading", background=[("active", c["button_hover"])])
    style.configure("TScrollbar", background=c["button"], troughcolor=c["bg"], arrowcolor=c["muted"],
                    borderwidth=0, **flat)
    style.map("TScrollbar", background=[("active", c["button_hover"])])
    style.configure("TProgressbar", background=c["accent"], troughcolor=c["border"], borderwidth=0,
                    lightcolor=c["accent"], darkcolor=c["accent"], bordercolor=c["border"])
    style.configure("Status.TFrame", background=c["card"])
    style.configure("Status.TLabel", background=c["card"], foreground=c["muted"])
    style.configure("Sep.TFrame", background=c["border"])
    return fonts
