"""Tema visual oscuro con la paleta de gd-brainfuck-web.

Tkinter no dibuja esquinas redondeadas, así que las piezas (tarjetas,
botones, campos, interruptores, etiquetas) se generan aquí como PNG con
suavizado, en Python puro, y se usan como elementos «image» de ttk que se
estiran por el centro (9-slice). Solo biblioteca estándar.
"""

from __future__ import annotations

import base64
import math
import struct
import sys
import zlib
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

# Paleta de gd-brainfuck-web (style.css) y tonos derivados.
P = {
    "bg": "#090b10",
    "side": "#0c0f14",
    "panel": "#10131a",
    "panel2": "#0d1016",
    "input": "#0c0f14",
    "raised": "#171b24",
    "hover": "#1d222d",
    "line": "#252a35",
    "line_soft": "#1b202a",
    "line_hover": "#3a4152",
    "text": "#edf1f7",
    "muted": "#8790a1",
    "dim": "#5d6575",
    "purple": "#8b7cf6",
    "purple2": "#a99eff",
    "accent": "#7c6ee6",
    "accent_hover": "#8b7cf6",
    "accent_down": "#6d60d4",
    "green": "#5ed6a5",
    "orange": "#f2ad67",
    "blue": "#69a8ff",
    "red": "#ed7373",
}

# Iconos: código de Segoe Fluent Icons / MDL2 Assets y alternativa Unicode.
ICONS = {
    "import": ("", "⬇"),
    "save": ("", "▣"),
    "code": ("", "‹›"),
    "levels": ("", "▤"),
    "objects": ("", "▦"),
    "triggers": ("", "ϟ"),
    "library": ("", "☰"),
    "tools": ("", "⚙"),
    "check": ("", "✓"),
    "circle": ("", "○"),
    "folder": ("", "▭"),
    "refresh": ("", "↻"),
    "paste": ("", "⎘"),
    "undo": ("", "↶"),
    "warning": ("", "!"),
    "info": ("", "i"),
    "shield": ("", "◈"),
    "shapes": ("\ue734", "★"),
}


# ----------------------------------------------------------------------
# Colores
# ----------------------------------------------------------------------
def rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def hexc(values) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in values)


def blend(fg: str, bg: str, alpha: float) -> str:
    """Color sólido de ``fg`` con opacidad ``alpha`` sobre ``bg``."""
    f, b = rgb(fg), rgb(bg)
    return hexc(b[i] + (f[i] - b[i]) * alpha for i in range(3))


# ----------------------------------------------------------------------
# Rasterizador mínimo: formas por distancia con signo → PNG RGBA
# ----------------------------------------------------------------------
def rrect(x0, y0, x1, y1, r):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2 - r, (y1 - y0) / 2 - r

    def sdf(px, py):
        qx, qy = abs(px - cx) - hx, abs(py - cy) - hy
        return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r
    return sdf


def circle(cx, cy, r):
    return lambda px, py: math.hypot(px - cx, py - cy) - r


def polyline(points, width):
    segments = list(zip(points, points[1:]))

    def sdf(px, py):
        best = 1e9
        for (ax, ay), (bx, by) in segments:
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(px - ax - t * dx, py - ay - t * dy))
        return best - width / 2
    return sdf


def triangle(points):
    (ax, ay), (bx, by), (cx, cy) = points
    edges = [((ax, ay), (bx, by)), ((bx, by), (cx, cy)), ((cx, cy), (ax, ay))]
    sign = 1 if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0 else -1

    def sdf(px, py):
        worst = -1e9
        for (x0, y0), (x1, y1) in edges:
            ex, ey = x1 - x0, y1 - y0
            worst = max(worst, -sign * (ex * (py - y0) - ey * (px - x0)) / math.hypot(ex, ey))
        return worst
    return sdf


def _color(spec) -> tuple[float, float, float, float]:
    color, alpha = (spec, 1.0) if isinstance(spec, str) else spec
    r, g, b = rgb(color)
    return r / 255, g / 255, b / 255, alpha


def raster(w: int, h: int, shapes, ss: int = 3) -> bytes:
    """Pinta ``shapes`` [(sdf, color)] en orden, con ``ss``×``ss`` muestras por píxel."""
    shapes = [(sdf, _color(color)) for sdf, color in shapes]
    offsets = [(i + 0.5) / ss for i in range(ss)]
    n = ss * ss
    out = bytearray()
    for y in range(h):
        out.append(0)  # filtro PNG «None»
        for x in range(w):
            # Lejos de cualquier borde (más de media diagonal), un solo punto basta.
            ds = [sdf(x + 0.5, y + 0.5) for sdf, _ in shapes]
            if all(abs(d) > 0.75 for d in ds):
                r = g = b = a = 0.0
                for d, (_sdf, (cr, cg, cb, ca)) in zip(ds, shapes):
                    if d <= 0:
                        r, g, b = cr * ca + r * (1 - ca), cg * ca + g * (1 - ca), cb * ca + b * (1 - ca)
                        a = ca + a * (1 - ca)
                if a <= 0:
                    out += b"\x00\x00\x00\x00"
                else:
                    out += bytes((round(r / a * 255), round(g / a * 255), round(b / a * 255), round(a * 255)))
                continue
            R = G = B = A = 0.0
            for oy in offsets:
                py = y + oy
                for ox in offsets:
                    px = x + ox
                    r = g = b = a = 0.0
                    for sdf, (cr, cg, cb, ca) in shapes:
                        if sdf(px, py) <= 0:
                            r, g, b = cr * ca + r * (1 - ca), cg * ca + g * (1 - ca), cb * ca + b * (1 - ca)
                            a = ca + a * (1 - ca)
                    R += r
                    G += g
                    B += b
                    A += a
            if A <= 0:
                out += b"\x00\x00\x00\x00"
            else:
                out += bytes((round(R / A * 255), round(G / A * 255), round(B / A * 255), round(A / n * 255)))
    return bytes(out)


def png(w: int, h: int, rgba_rows: bytes) -> bytes:
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rgba_rows, 9)) + chunk(b"IEND", b""))


_PNG_CACHE: dict[tuple[str, int, int], str] = {}


class Theme:
    """Imágenes, fuentes e iconos del tema (las imágenes deben seguir vivas)."""

    def __init__(self, root: tk.Misc):
        self.root = root
        self.images: dict[str, tk.PhotoImage] = {}
        available = set(tkfont.families(root))

        def pick(names, fallback):
            return next((name for name in names if name in available), fallback)
        self.family = pick(("Segoe UI Variable Text", "Segoe UI", "Inter", "Cantarell", "Ubuntu", "Noto Sans",
                            "DejaVu Sans"), tkfont.nametofont("TkDefaultFont", root).actual("family"))
        self.display = pick(("Segoe UI Variable Display", "Segoe UI Semibold", "Segoe UI", "Inter",
                             "Cantarell", "Ubuntu", "Noto Sans"), self.family)
        self.mono = pick(("JetBrains Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono",
                          "Liberation Mono"), "TkFixedFont")
        self.icon_family = pick(("Segoe Fluent Icons", "Segoe MDL2 Assets"), None)

    # Compatibilidad con el código que usa app.fonts["family"] / ["mono"]
    def __getitem__(self, key: str) -> str:
        return {"family": self.family, "mono": self.mono, "display": self.display}[key]

    def icon(self, name: str) -> str:
        code, fallback = ICONS[name]
        return code if self.icon_family else fallback

    def icon_font(self, size: int = 12):
        return (self.icon_family, size) if self.icon_family else (self.family, size)

    def image(self, name: str, w: int, h: int, shapes) -> tk.PhotoImage:
        # La paleta es fija: cada pieza se rasteriza una vez por proceso.
        key = (name, w, h)
        data = _PNG_CACHE.get(key)
        if data is None:
            data = _PNG_CACHE[key] = base64.b64encode(png(w, h, raster(w, h, shapes))).decode("ascii")
        self.images[name] = tk.PhotoImage(master=self.root, data=data)
        return self.images[name]

    def box(self, name: str, r: int, fill, border=None, bw: float = 1.0, center: int = 24) -> tk.PhotoImage:
        """Rectángulo redondeado para 9-slice. ``center`` es el trozo que Tk repite para
        rellenar: en piezas grandes (tarjetas) debe ser grande, o cada repintado dibuja
        miles de copias."""
        size = 2 * r + center
        shapes = []
        if border:
            shapes.append((rrect(0, 0, size, size, r), border))
            shapes.append((rrect(bw, bw, size - bw, size - bw, max(r - bw, 0.5)), fill))
        else:
            shapes.append((rrect(0, 0, size, size, r), fill))
        return self.image(name, size, size, shapes)


def _element(style: ttk.Style, name: str, normal, states=(), border=8, sticky="nsew"):
    # Sin -width/-height, el tamaño de la imagen (con su centro grande) sería el mínimo del widget.
    # Y sin -padding, el borde también sería margen interior (botones y campos enormes).
    size = {"width": 2 * border + 2, "height": 2 * border + 2, "padding": 2} if border else {}
    style.element_create(name, "image", normal, *states, border=border, sticky=sticky, **size)


def dark_title_bar(root: tk.Tk) -> None:
    """Barra de título oscura en Windows 10/11 (sin efecto en otros sistemas)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        on = ctypes.c_int(1)
        for attribute in (20, 19):   # DWMWA_USE_IMMERSIVE_DARK_MODE (nuevo y antiguo)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(on), ctypes.sizeof(on)) == 0:
                break
        r, g, b = rgb(P["side"])
        caption = ctypes.c_int(r | (g << 8) | (b << 16))   # COLORREF 0x00BBGGRR (Windows 11)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except Exception:  # noqa: BLE001 — puramente estético
        pass


def _label_layout(element: str):
    return [(element, {"sticky": "nsew", "children": [
        ("Label.padding", {"sticky": "nsew", "children": [("Label.label", {"sticky": "nsew"})]})]})]


def apply(root: tk.Tk) -> Theme:
    t = Theme(root)
    c = P
    F = t.family
    style = ttk.Style(root)
    style.theme_use("clam")
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        tkfont.nametofont(name, root).configure(family=F, size=10)

    root.configure(background=c["bg"])
    for key, value in (
        ("*Text.background", c["input"]), ("*Text.foreground", c["text"]), ("*Text.insertBackground", c["text"]),
        ("*Text.relief", "flat"), ("*Text.borderWidth", 0), ("*Text.highlightThickness", 1),
        ("*Text.highlightBackground", c["line"]), ("*Text.highlightColor", c["purple"]),
        ("*Text.selectBackground", blend(c["purple"], c["input"], 0.35)), ("*Text.selectForeground", c["text"]),
        ("*Text.padX", 10), ("*Text.padY", 8), ("*Toplevel.background", c["panel"]),
        ("*TCombobox*Listbox.background", c["raised"]), ("*TCombobox*Listbox.foreground", c["text"]),
        ("*TCombobox*Listbox.selectBackground", blend(c["purple"], c["raised"], 0.3)),
        ("*TCombobox*Listbox.selectForeground", c["text"]), ("*TCombobox*Listbox.font", (F, 10)),
        ("*TCombobox*Listbox.borderWidth", 0), ("*TCombobox*Listbox.highlightThickness", 0),
        ("*Menu.background", c["raised"]), ("*Menu.foreground", c["text"]),
    ):
        root.option_add(key, value)

    style.configure(".", background=c["panel"], foreground=c["text"], font=(F, 10), troughcolor=c["input"],
                    focuscolor=c["purple"], selectbackground=blend(c["purple"], c["panel"], 0.3),
                    selectforeground=c["text"], insertcolor=c["text"], fieldbackground=c["input"],
                    bordercolor=c["line"], lightcolor=c["panel"], darkcolor=c["panel"])

    def soft(color, on, a):
        return blend(color, on, a)

    # -- piezas redondeadas --------------------------------------------------
    _element(style, "Card.bg", t.box("card", 14, c["panel"], c["line"], center=160), border=16)
    _element(style, "Pill.bg", t.box("pill", 14, c["panel"], c["line"], center=60), border=15)
    for kind, color in (("Ok", c["green"]), ("Error", c["red"]), ("Warn", c["orange"])):
        _element(style, f"{kind}Box.bg", t.box(f"{kind}box", 10, soft(color, c["panel"], 0.09),
                                               soft(color, c["panel"], 0.35), center=80), border=12)
        style.layout(f"{kind}Box.TFrame", [(f"{kind}Box.bg", {"sticky": "nsew"})])
        style.configure(f"{kind}Box.TFrame", background=c["panel"])
        style.configure(f"{kind}Box.TLabel", background=soft(color, c["panel"], 0.09), foreground=color,
                        font=(F, 10))

    _element(style, "Btn.bg", t.box("btn", 8, c["raised"], c["line"], center=40),
             [("disabled", t.box("btn_d", 8, c["panel"], c["line_soft"], center=40)),
              ("pressed", t.box("btn_p", 8, c["panel2"], c["line_hover"], center=40)),
              ("active", t.box("btn_h", 8, c["hover"], c["line_hover"], center=40))], border=10)
    _element(style, "Accent.bg", t.box("acc", 10, c["accent"], center=60),
             [("disabled", t.box("acc_d", 10, c["raised"], c["line"], center=60)),
              ("pressed", t.box("acc_p", 10, c["accent_down"], center=60)),
              ("active", t.box("acc_h", 10, c["accent_hover"], center=60))], border=12)
    _element(style, "Field.bg", t.box("field", 8, c["input"], c["line"], center=60),
             [("disabled", t.box("field_d", 8, c["panel"], c["line_soft"], center=60)),
              ("focus", t.box("field_f", 8, c["input"], c["purple"], center=60)),
              ("active", t.box("field_h", 8, c["input"], c["line_hover"], center=60))], border=10)

    for name, color, alpha in (("Purple", c["purple2"], 0.13), ("Green", c["green"], 0.12),
                               ("Blue", c["blue"], 0.12), ("Orange", c["orange"], 0.12),
                               ("Red", c["red"], 0.12), ("Gray", "#ffffff", 0.05)):
        _element(style, f"Tag{name}.bg", t.box(f"tag{name}", 6, soft(color, c["panel"], alpha)), border=8)
        style.layout(f"Tag{name}.TLabel", _label_layout(f"Tag{name}.bg"))
        style.configure(f"Tag{name}.TLabel", foreground=color if name != "Gray" else c["muted"],
                        background=c["panel"], font=(F, 9, "bold"), padding=(8, 2))

    for name, color in (("Badge", c["purple2"]), ("BadgeDone", c["green"])):
        _element(style, f"{name}.bg", t.box(name, 9, soft(color, c["panel"], 0.13),
                                            soft(color, c["panel"], 0.4)), border=11)
        style.layout(f"{name}.TLabel", _label_layout(f"{name}.bg"))
        style.configure(f"{name}.TLabel", foreground=color, background=c["panel"], font=(F, 11, "bold"),
                        padding=(8, 5), anchor="center")

    def switch(name, track, knob, x):
        return t.image(name, 40, 22, [(rrect(0, 0, 40, 22, 11), track), (circle(x, 11, 7.5), knob)])
    _element(style, "Switch.ind", switch("sw_off", c["line"], c["muted"], 11),
             [("disabled selected", switch("sw_don", c["line_soft"], c["dim"], 29)),
              ("disabled", switch("sw_doff", c["line_soft"], c["dim"], 11)),
              ("selected", switch("sw_on", c["accent"], "#ffffff", 29))], border=0, sticky="")

    def check(name, on):
        shapes = [(rrect(0, 0, 18, 18, 5), c["accent"] if on else c["line_hover"]),
                  (rrect(1, 1, 17, 17, 4), c["accent"] if on else c["input"])]
        if on:
            shapes.append((polyline([(4.6, 9.4), (7.6, 12.3), (13.4, 5.8)], 1.9), "#ffffff"))
        return t.image(name, 18, 18, shapes)
    _element(style, "Check.ind", check("chk_off", False), [("selected", check("chk_on", True))],
             border=0, sticky="")

    def radio(name, on):
        shapes = [(circle(9, 9, 9), c["accent"] if on else c["line_hover"]), (circle(9, 9, 8), c["input"])]
        if on:
            shapes.append((circle(9, 9, 4.2), c["purple"]))
        return t.image(name, 18, 18, shapes)
    _element(style, "Radio.ind", radio("rad_off", False), [("selected", radio("rad_on", True))],
             border=0, sticky="")

    _element(style, "Combo.arrow", t.image("chev", 22, 18, [(polyline([(7, 7), (11, 11), (15, 7)], 1.7),
                                                             c["muted"])]), border=0, sticky="")
    for orient, (w, h) in (("Vertical", (10, 30)), ("Horizontal", (30, 10))):
        thumb = t.image(f"thumb{orient}", w, h, [(rrect(2, 2, w - 2, h - 2, 3), c["line"])])
        hover = t.image(f"thumbh{orient}", w, h, [(rrect(2, 2, w - 2, h - 2, 3), c["line_hover"])])
        _element(style, f"Dark.{orient}.Scrollbar.thumb", thumb, [("active", hover)], border=5)
    t.image("logo", 40, 40, [(rrect(0, 0, 40, 40, 11), c["accent"]),
                             (rrect(0, 0, 40, 21, 11), (c["purple2"], 0.35)),
                             (triangle([(11.5, 28.5), (20, 11.5), (28.5, 28.5)]), "#ffffff")])

    # -- layouts --------------------------------------------------------------
    def button_layout(element):
        return [(element, {"sticky": "nsew", "children": [("Button.padding", {"sticky": "nsew", "children": [
            ("Button.label", {"sticky": "nsew"})]})]})]
    style.layout("TButton", button_layout("Btn.bg"))
    style.layout("Accent.TButton", button_layout("Accent.bg"))
    style.layout("AccentSmall.TButton", button_layout("Accent.bg"))
    style.layout("Ghost.TButton", [("Button.padding", {"sticky": "nsew", "children": [
        ("Button.label", {"sticky": "nsew"})]})])
    style.layout("Card.TFrame", [("Card.bg", {"sticky": "nsew"})])
    style.layout("Pill.TFrame", [("Pill.bg", {"sticky": "nsew"})])
    style.layout("TEntry", [("Field.bg", {"sticky": "nsew", "children": [
        ("Entry.padding", {"sticky": "nsew", "children": [("Entry.textarea", {"sticky": "nsew"})]})]})])
    style.layout("TCombobox", [("Field.bg", {"sticky": "nsew", "children": [
        ("Combo.arrow", {"side": "right", "sticky": ""}),
        ("Combobox.padding", {"sticky": "nsew", "children": [("Combobox.textarea", {"sticky": "nsew"})]})]})])
    for name, ind in (("TCheckbutton", "Check.ind"), ("TRadiobutton", "Radio.ind"),
                      ("Switch.TCheckbutton", "Switch.ind"), ("SideSwitch.TCheckbutton", "Switch.ind"),
                      ("SideSwitchSmall.TCheckbutton", "Switch.ind")):
        style.layout(name, [(ind, {"side": "left", "sticky": ""}), ("Checkbutton.padding", {
            "sticky": "nsew", "children": [("Checkbutton.label", {"sticky": "nsew"})]})])
    for orient, sticky in (("Vertical", "ns"), ("Horizontal", "we")):
        style.layout(f"{orient}.TScrollbar", [(f"{orient}.Scrollbar.trough", {"sticky": sticky, "children": [
            (f"Dark.{orient}.Scrollbar.thumb", {"expand": "1", "sticky": "nsew"})]})])
    style.layout("Pages.TNotebook", [("Notebook.client", {"sticky": "nsew"})])
    style.layout("Pages.TNotebook.Tab", [])

    # -- configuración -------------------------------------------------------
    style.configure("TButton", foreground=c["text"], padding=(16, 7), font=(F, 10))
    # Fondo fijo: se ve por las esquinas transparentes (clam lo aclara al desactivar o pulsar).
    any_state = [(state, c["panel"]) for state in ("disabled", "pressed", "active")]
    style.map("TButton", foreground=[("disabled", c["dim"])], background=any_state)
    style.configure("Accent.TButton", foreground="#ffffff", padding=(22, 12), font=(F, 11, "bold"))
    style.map("Accent.TButton", foreground=[("disabled", c["dim"])], background=any_state)
    style.configure("AccentSmall.TButton", foreground="#ffffff", padding=(12, 6), font=(F, 10, "bold"))
    style.map("AccentSmall.TButton", foreground=[("disabled", c["dim"])], background=any_state)
    style.configure("Ghost.TButton", foreground=c["purple2"], background=c["panel"], padding=(6, 4),
                    font=(F, 10, "bold"))
    style.map("Ghost.TButton", foreground=[("disabled", c["dim"]), ("active", c["text"])],
              background=[("active", c["panel"])])
    style.configure("TEntry", foreground=c["text"], fieldbackground=c["input"], padding=(10, 6))
    style.map("TEntry", fieldbackground=[("disabled", c["panel"])], foreground=[("disabled", c["dim"])])
    style.configure("TCombobox", foreground=c["text"], fieldbackground=c["input"], padding=(10, 6),
                    selectbackground=c["input"], selectforeground=c["text"])
    style.map("TCombobox", fieldbackground=[("readonly", c["input"]), ("disabled", c["panel"])],
              selectbackground=[("readonly", c["input"])], selectforeground=[("readonly", c["text"])],
              foreground=[("disabled", c["dim"])])
    style.configure("Big.TCombobox", padding=(12, 8), font=(F, 11))
    for name, bg in (("TCheckbutton", c["panel"]), ("TRadiobutton", c["panel"]),
                     ("Switch.TCheckbutton", c["panel"]), ("SideSwitch.TCheckbutton", c["side"]),
                     ("SideSwitchSmall.TCheckbutton", c["side"])):
        style.configure(name, background=bg, foreground=c["text"], padding=(10, 3, 0, 3))
        style.map(name, background=[("active", bg)], foreground=[("disabled", c["dim"])])
    style.configure("SideSwitch.TCheckbutton", font=(F, 10, "bold"))
    style.configure("SideSwitchSmall.TCheckbutton", font=(F, 9), foreground=c["muted"])

    style.configure("TFrame", background=c["panel"])
    style.configure("Bg.TFrame", background=c["bg"])
    style.configure("Side.TFrame", background=c["side"])
    style.configure("Line.TFrame", background=c["line_soft"])
    style.configure("Card.TFrame", background=c["bg"])
    style.configure("Pill.TFrame", background=c["bg"])
    style.configure("TLabelframe", background=c["panel"], bordercolor=c["line"], lightcolor=c["line"],
                    darkcolor=c["line"], relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=c["panel"], foreground=c["muted"], font=(F, 9, "bold"))
    style.configure("TPanedwindow", background=c["bg"])
    style.configure("Sash", sashthickness=14, gripcount=0, background=c["bg"], lightcolor=c["bg"],
                    darkcolor=c["bg"], bordercolor=c["bg"])
    style.configure("Pages.TNotebook", background=c["panel"], borderwidth=0, bordercolor=c["panel"],
                    lightcolor=c["panel"], darkcolor=c["panel"], tabmargins=0)
    style.configure("Treeview", background=c["panel2"], fieldbackground=c["panel2"], foreground=c["text"],
                    rowheight=28, borderwidth=0, bordercolor=c["line"], lightcolor=c["panel2"],
                    darkcolor=c["panel2"])
    style.map("Treeview", background=[("selected", blend(c["purple"], c["panel2"], 0.22))],
              foreground=[("selected", c["text"])])
    style.configure("Treeview.Heading", background=c["raised"], foreground=c["muted"], font=(F, 9, "bold"),
                    relief="flat", padding=(8, 6), bordercolor=c["line"], lightcolor=c["raised"],
                    darkcolor=c["raised"])
    style.map("Treeview.Heading", background=[("active", c["hover"])])
    style.configure("TScrollbar", troughcolor=c["panel"], background=c["panel"], bordercolor=c["panel"],
                    lightcolor=c["panel"], darkcolor=c["panel"])
    style.configure("TProgressbar", background=c["purple"], troughcolor=c["line_soft"], bordercolor=c["panel"],
                    lightcolor=c["purple"], darkcolor=c["purple"], thickness=4)

    # Textos
    style.configure("TLabel", background=c["panel"], foreground=c["text"])
    for prefix, bg in (("", c["panel"]), ("Bg", c["bg"]), ("Side", c["side"])):
        style.configure(f"{prefix}Muted.TLabel", background=bg, foreground=c["muted"])
        style.configure(f"{prefix}Dim.TLabel", background=bg, foreground=c["dim"])
        style.configure(f"{prefix}Section.TLabel", background=bg, foreground=c["dim"], font=(F, 8, "bold"))
    style.configure("CardMuted.TLabel", background=c["panel"], foreground=c["muted"])
    style.configure("CardTitle.TLabel", background=c["panel"], foreground=c["text"], font=(t.display, 12, "bold"))
    style.configure("Strong.TLabel", background=c["panel"], foreground=c["text"], font=(F, 10, "bold"))
    style.configure("H1.TLabel", background=c["bg"], foreground=c["text"], font=(t.display, 21, "bold"))
    style.configure("Sub.TLabel", background=c["bg"], foreground=c["muted"], font=(F, 10))
    style.configure("Brand.TLabel", background=c["side"], foreground=c["text"], font=(t.display, 12, "bold"))
    style.configure("Logo.TLabel", background=c["side"])
    style.configure("Ok.TLabel", background=c["panel"], foreground=c["green"])
    style.configure("Warn.TLabel", background=c["panel"], foreground=c["orange"])
    style.configure("Error.TLabel", background=c["panel"], foreground=c["red"])
    for name, color in (("Icon", c["muted"]), ("IconOk", c["green"]), ("IconDim", c["dim"]),
                        ("IconPurple", c["purple2"]), ("IconWarn", c["orange"])):
        style.configure(f"{name}.TLabel", background=c["panel"], foreground=color, font=t.icon_font(11))
    style.configure("PillText.TLabel", background=c["panel"], foreground=c["muted"], font=(F, 9))
    for kind, color in (("Idle", c["dim"]), ("Ok", c["green"]), ("Busy", c["purple"]), ("Error", c["red"])):
        style.configure(f"Dot{kind}.TLabel", background=c["panel"], foreground=color, font=(F, 9))
    style.configure("Version.TLabel", background=c["side"], foreground=c["dim"], font=(F, 9))

    # Elementos pulsables: barra lateral («Nav») y tarjetas de nivel («Tile»)
    sel_side = blend(c["purple"], c["side"], 0.14)
    sel_panel = blend(c["purple"], c["panel"], 0.10)
    variants = {
        "Nav": {"": (None, None, c["side"], c["muted"], c["dim"]),
                "Hover": (c["raised"], None, c["raised"], c["text"], c["muted"]),
                "Sel": (sel_side, None, sel_side, c["text"], c["purple2"])},
        "Tile": {"": (c["panel2"], c["line"], c["panel2"], c["text"], c["muted"]),
                 "Hover": (c["raised"], c["line_hover"], c["raised"], c["text"], c["muted"]),
                 "Sel": (sel_panel, c["purple"], sel_panel, c["text"], c["purple2"])},
    }
    for kind, states in variants.items():
        outer = c["side"] if kind == "Nav" else c["panel"]
        for state, (fill, border, bg, fg, accent) in states.items():
            name = f"{kind}{state}"
            if fill:
                _element(style, f"{name}.bg", t.box(name, 9, fill, border, center=60), border=11)
                style.layout(f"{name}.TFrame", [(f"{name}.bg", {"sticky": "nsew"})])
                style.configure(f"{name}.TFrame", background=outer)
            else:
                style.configure(f"{name}.TFrame", background=bg)
            style.configure(f"{name}Inner.TFrame", background=bg)
            style.configure(f"{name}Text.TLabel", background=bg, foreground=fg,
                            font=(F, 10, "bold" if state == "Sel" or kind == "Tile" else "normal"))
            style.configure(f"{name}Icon.TLabel", background=bg, foreground=accent,
                            font=t.icon_font(12 if kind == "Nav" else 14))
            style.configure(f"{name}Sub.TLabel", background=bg,
                            foreground=accent if state == "Sel" else c["muted"], font=(F, 9))
    return t


class Pressable(ttk.Frame):
    """Elemento pulsable con fondo redondeado: icono, texto y subtítulo opcional.

    ``kind`` es «Nav» (barra lateral) o «Tile» (tarjetas de nivel).
    """

    def __init__(self, parent, theme: Theme, kind: str, text: str, icon: str | None = None,
                 subtitle: str | None = None, command=None, padding=(12, 9)):
        super().__init__(parent, style=f"{kind}.TFrame", padding=padding, cursor="hand2")
        self.kind, self.command = kind, command
        self.selected = self.hover = False
        self.parts: list[tuple[ttk.Label, str]] = []
        if icon:
            label = ttk.Label(self, text=theme.icon(icon), style=f"{kind}Icon.TLabel", cursor="hand2")
            label.pack(side="left", padx=(0, 12))
            self.parts.append((label, "Icon"))
        self.inner = ttk.Frame(self, style=f"{kind}Inner.TFrame", cursor="hand2")
        self.inner.pack(side="left", fill="x", expand=True)
        self.text_label = ttk.Label(self.inner, text=text, style=f"{kind}Text.TLabel", cursor="hand2", anchor="w")
        self.text_label.pack(fill="x")
        self.parts.append((self.text_label, "Text"))
        if subtitle is not None:
            sub = ttk.Label(self.inner, text=subtitle, style=f"{kind}Sub.TLabel", cursor="hand2", anchor="w")
            sub.pack(fill="x")
            self.parts.append((sub, "Sub"))
        for widget in (self, self.inner, *[label for label, _ in self.parts]):
            widget.bind("<Enter>", self._enter, add="+")
            widget.bind("<Leave>", self._leave, add="+")
            widget.bind("<Button-1>", self._click, add="+")

    def _paint(self):
        state = "Sel" if self.selected else "Hover" if self.hover else ""
        self.configure(style=f"{self.kind}{state}.TFrame")
        self.inner.configure(style=f"{self.kind}{state}Inner.TFrame")
        for label, part in self.parts:
            label.configure(style=f"{self.kind}{state}{part}.TLabel")

    def _enter(self, _event):
        if not self.hover:
            self.hover = True
            self._paint()

    def _leave(self, event):
        inside = self.winfo_containing(event.x_root, event.y_root)
        if inside is None or not str(inside).startswith(str(self)):
            self.hover = False
            self._paint()

    def _click(self, _event):
        if self.command:
            self.command()

    def set_selected(self, selected: bool):
        if selected != self.selected:
            self.selected = selected
            self._paint()
