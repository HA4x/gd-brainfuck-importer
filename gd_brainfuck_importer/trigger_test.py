"""Prueba mínima de triggers con efectos visibles (fase 4, inject5).

Cada caso mueve o hace desaparecer un bloque concreto, junto a un bloque de
control al que nada apunta. Los triggers usan exactamente las claves y la
forma de los que escribe GD 2.1 (Future Funk 2 y brainfcktest): todos llevan
36,1; un Move lleva 28/29/10/30/85; un Toggle solo 51 (y 56 si activa).

Qué se pone a prueba (hipótesis, nada verificado):
- 51 = grupo objetivo; 57 = grupos del bloque.
- Toggle (1049) sin 56 desactiva el grupo.
- Move (901): 28/29 desplazamiento, 10 duración.
- Spawn (1268) activa un grupo; 62 = «spawn triggered» (no se activa al pasar).
- Pickup (1817) suma 77 al item 80; Count (1611) actúa sobre 51 cuando el
  item 80 llega a 77 (sin 56: desactiva).

La prueba describe qué observar; el usuario anota lo que ve.
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
from dataclasses import dataclass
from pathlib import Path

from .import_check import Check, verify_build
from .property_test import build_objects_test
from .safe_io import sha256_file

TRIGGER_X = 300      # columna de triggers que se activan al pasar
BLOCK_Y = 165        # bloques flotando (el jugador pasa por debajo)


@dataclass(frozen=True)
class TriggerCase:
    name: str
    tests: str
    objects: tuple[str, ...]
    look: str


def _label(x: float, text: str) -> str:
    encoded = base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii")
    return f"1,914,2,{x:g},3,{BLOCK_Y + 45},31,{encoded}"


CASES: tuple[TriggerCase, ...] = (
    TriggerCase(
        "A", "Toggle (1049): 51 grupo objetivo, sin 56",
        (f"1,1049,2,{TRIGGER_X},3,45,36,1,51,1", f"1,1,2,600,3,{BLOCK_Y},57,1", _label(600, "A")),
        "¿El bloque A desaparece? ¿Cuándo (al pasar x=300 / nunca)?",
    ),
    TriggerCase(
        "B", "Move (901): 51, 28=0, 29=60, 10=0.5",
        (f"1,901,2,{TRIGGER_X},3,75,36,1,51,2,28,0,29,60,10,0.5,30,0,85,2",
         f"1,1,2,720,3,{BLOCK_Y},57,2", _label(720, "B")),
        "¿El bloque B se mueve? ¿Hacia dónde, cuántos bloques y en cuánto tiempo aproximado?",
    ),
    TriggerCase(
        "C", "Spawn (1268) → grupo 3 que contiene un Toggle con 62=1 → bloque C",
        (f"1,1268,2,{TRIGGER_X},3,105,36,1,51,3",
         "1,1049,2,3000,3,45,57,3,62,1,36,1,51,4",
         f"1,1,2,1500,3,{BLOCK_Y},57,4", _label(1500, "C")),
        "¿El bloque C ya ha desaparecido cuando aparece en pantalla? ¿O sigue al pasar el jugador?",
    ),
    TriggerCase(
        "D", "Count (1611) item 7 = 3 → grupo 5; Pickup (1817) item 7 += 3",
        (f"1,1611,2,{TRIGGER_X - 20},3,135,36,1,51,5,80,7,77,3",
         f"1,1817,2,{TRIGGER_X},3,135,36,1,80,7,77,3",
         f"1,1,2,900,3,{BLOCK_Y},57,5", _label(900, "D")),
        "¿El bloque D desaparece? ¿Cuándo?",
    ),
    TriggerCase(
        "E", "control de D: Count sobre el item 8, que nadie modifica → grupo 6",
        (f"1,1611,2,{TRIGGER_X - 20},3,165,36,1,51,6,80,8,77,3",
         f"1,1,2,1020,3,{BLOCK_Y},57,6", _label(1020, "E")),
        "El bloque E debería comportarse distinto de D si Count depende del item. ¿Qué hace?",
    ),
    TriggerCase(
        "F", "control general: bloque sin grupo, nada apunta a él",
        (f"1,1,2,1620,3,{BLOCK_Y}", _label(1620, "F")),
        "¿El bloque F sigue en su sitio todo el tiempo?",
    ),
)


# --------------------------------------------------------------------------
# inject6: mismos casos, pero visibles al jugar (lección de inject5)
# --------------------------------------------------------------------------
# En inject5 todos los triggers estaban en x = 280–300 y los bloques hasta
# 1 300 unidades más adelante: los efectos ocurrían fuera de pantalla, y las
# etiquetas (45 unidades por encima) se confundían con los bloques al
# seleccionarlos. Aquí cada caso tiene su trigger 150 unidades antes de su
# bloque, los casos están separados 450 unidades y las etiquetas, 60 por
# encima. Las claves de cada trigger son las mismas que en inject5 (ya
# vistas en el editor de GD 2.1).
V2_BLOCK_Y = 105
V2_LABEL_DY = 60


def _label_v2(x: float, text: str) -> str:
    encoded = base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii")
    return f"1,914,2,{x:g},3,{V2_BLOCK_Y + V2_LABEL_DY},31,{encoded}"


def _block_v2(x: float, group: int | None) -> str:
    return f"1,1,2,{x:g},3,{V2_BLOCK_Y}" + (f",57,{group}" if group else "")


CASES_V2: tuple[TriggerCase, ...] = (
    TriggerCase(
        "A", "Toggle (1049): 51=1, sin 56 → bloque A (57=1)",
        ("1,1049,2,450,3,15,36,1,51,1", _block_v2(600, 1), _label_v2(600, "A")),
        "Al pasar el jugador por x ≈ 450 (A está en pantalla): ¿A desaparece?",
    ),
    TriggerCase(
        "B", "Move (901): 51=2, 28=0, 29=60 (editor: Move Y 20), 10=0.5 → bloque B",
        ("1,901,2,900,3,15,36,1,51,2,28,0,29,60,10,0.5,30,0,85,2", _block_v2(1050, 2), _label_v2(1050, "B")),
        "¿B se mueve? ¿Hacia dónde y cuántos bloques (cuadrados del tamaño de B)? ¿Tarda medio segundo?",
    ),
    TriggerCase(
        "C", "Spawn (1268) 51=3 → grupo 3 = Toggle con 62=1 al final (x=4200) → bloque C (57=4)",
        ("1,1268,2,1350,3,15,36,1,51,3", "1,1049,2,4200,3,15,57,3,62,1,36,1,51,4",
         _block_v2(1500, 4), _label_v2(1500, "C")),
        "Al pasar por x ≈ 1350: ¿C desaparece en ese momento, al final del nivel o nunca?",
    ),
    TriggerCase(
        "D", "Count (1611) item 7 = 3 → grupo 5; Pickup (1817) item 7 += 3 → bloque D",
        ("1,1611,2,1780,3,15,36,1,51,5,80,7,77,3", "1,1817,2,1800,3,15,36,1,80,7,77,3",
         _block_v2(1950, 5), _label_v2(1950, "D")),
        "Al pasar por x ≈ 1800: ¿D desaparece?",
    ),
    TriggerCase(
        "E", "control de D: Count sobre el item 8 (nadie lo cambia) → bloque E",
        ("1,1611,2,2230,3,15,36,1,51,6,80,8,77,3", _block_v2(2400, 6), _label_v2(2400, "E")),
        "¿E se queda? (si desaparece, el Count no depende del item)",
    ),
    TriggerCase(
        "F", "control general: bloque sin grupo",
        (_block_v2(2850, None), _label_v2(2850, "F")),
        "¿F se queda siempre?",
    ),
)

# --------------------------------------------------------------------------
# inject8 (GD 2.2): modos del Instant Count (88), Activate Group (56) y
# opciones del Pickup (449, 139)
# --------------------------------------------------------------------------
# Hipótesis por comprobar (inventario del guardado 2.2 del usuario: 458
# Instant Count con 88 = 1, 2 o sin 88): sin 88 = igual, 1 y 2 = mayor/menor
# en algún orden. El item 11 vale 2 (Pickup al principio) y el item 12 vale 0
# (nadie lo toca). Cada Instant Count se activa al pasar el jugador y, si su
# comparación es cierta, «activa» (56=1) un grupo que solo contiene un Toggle
# «Spawn Triggered» situado al final del nivel; ese Toggle apaga el bloque del
# caso. Como en inject7 (caso C), el Toggle está lejos: si el bloque
# desaparece al pasar por su Instant Count, Activate Group ejecutó el Toggle.
V3_SETUP_PICKUP = "1,1817,2,300,3,15,36,1,80,11,77,2"


def _instant_count(x: float, item: int, value: int, target: int, mode: int | None) -> str:
    text = f"1,1811,2,{x:g},3,15,36,1,80,{item}"
    if value:
        text += f",77,{value}"
    text += f",51,{target},56,1"
    return text + (f",88,{mode}" if mode is not None else "")


def _v3_case(letter: str, x: float, item: int, value: int, mode: int | None, n: int) -> TriggerCase:
    spawned, block_group = 30 + n, 40 + n
    mode_text = "sin 88" if mode is None else f"88={mode}"
    item_value = {11: 2, 12: 0}[item]
    return TriggerCase(
        letter,
        f"Instant Count (1811) item {item} (= {item_value}) comparado con {value}, {mode_text} "
        f"→ activa grupo {spawned} (Toggle «Spawn Triggered» al final) → bloque {letter}",
        (_instant_count(x, item, value, spawned, mode),
         f"1,1049,2,{4500 + 30 * n:g},3,15,57,{spawned},62,1,36,1,51,{block_group}",
         _block_v2(x + 150, block_group), _label_v2(x + 150, letter)),
        f"Al pasar por x ≈ {x:g}: ¿{letter} desaparece (justo antes de llegar a él) o se queda?",
    )


CASES_V3: tuple[TriggerCase, ...] = (
    TriggerCase(
        "P", "preparación: Pickup item 11 += 2 (al pasar, x=300); el item 12 no lo toca nadie",
        (V3_SETUP_PICKUP,),
        "Nada visible: deja el item 11 en 2 antes del primer caso.",
    ),
    _v3_case("G", 600, 11, 1, None, 1),
    _v3_case("H", 1050, 11, 1, 1, 2),
    _v3_case("I", 1500, 11, 1, 2, 3),
    _v3_case("J", 1950, 12, 0, None, 4),
    _v3_case("K", 2400, 12, 1, 1, 5),
    _v3_case("L", 2850, 12, 1, 2, 6),
    TriggerCase(
        "Q", "editor (no se ejecutan: Spawn Triggered en el grupo 99, que nadie lanza): "
             "Pickup con 449=1 (x=3300) y Pickup con 139=1 (x=3360)",
        ("1,1817,2,3300,3,15,57,99,62,1,36,1,80,30,77,1,449,1",
         "1,1817,2,3360,3,15,57,99,62,1,36,1,80,31,77,1,139,1"),
        "En el editor, Edit Object de cada uno: ¿qué casillas aparecen marcadas "
        "(Multiply, Divide, Override…)?",
    ),
)

# --------------------------------------------------------------------------
# inject9 (GD 2.2): Multi Trigger (87) en un bucle y Override (139) del Pickup
# --------------------------------------------------------------------------
# Bucle M: Spawn (al pasar) → grupo 60 = {Pickup item 13 += 1; Spawn → 61 con
# 0.1 s}; grupo 61 = {Instant Count item 13 < 3 → activa 60; item 13 = 3 →
# activa 62 (Toggle → M); item 13 > 3 → activa 63 (Toggle → O)}. Todos con
# 62 (Spawn Triggered) y 87 (Multi Trigger, hipótesis). Si 87 permite repetir,
# el item llega a 3 y se para: M desaparece y O se queda.
# Control N: el mismo bucle (item 14, grupos 64–66) SIN 87.
# Override: item 15 += 5 (al pasar) y luego Pickup item 15 con 139=1 y
# Count 2: si fija, item 15 = 2 → P desaparece; si suma, = 7 → R desaparece.
def _spawned(x: float, group: int, body: str, multi: bool) -> str:
    return f"1,{body.split(',', 1)[0]},2,{x:g},3,15,57,{group},62,1" + (",87,1" if multi else "") + \
        ",36,1," + body.split(",", 1)[1]


def _loop(item: int, g_body: int, g_check: int, g_done: int, multi: bool, x0: float) -> tuple[str, ...]:
    return (
        _spawned(x0, g_body, f"1817,80,{item},77,1", multi),
        _spawned(x0 + 30, g_body, f"1268,51,{g_check},63,0.1", multi),
        _spawned(x0 + 60, g_check, f"1811,80,{item},77,3,51,{g_body},56,1,88,2", multi),
        _spawned(x0 + 90, g_check, f"1811,80,{item},77,3,51,{g_done},56,1", multi),
    )


CASES_V4: tuple[TriggerCase, ...] = (
    TriggerCase(
        "M", "bucle con 87 (Multi Trigger): item 13 += 1 cada 0.1 s mientras item 13 < 3; "
             "item 13 = 3 → Toggle → bloque M",
        ("1,1268,2,450,3,15,36,1,51,60",
         *_loop(13, 60, 61, 62, True, 4500),
         "1,1049,2,4620,3,15,57,62,62,1,36,1,51,72",
         _block_v2(750, 72), _label_v2(750, "M")),
        "Al pasar por x ≈ 450: ¿M desaparece (≈ 0.3 s después, antes de llegar a él) o se queda?",
    ),
    TriggerCase(
        "O", "detector de exceso del bucle M: item 13 > 3 → Toggle → bloque O",
        (_spawned(4650, 61, "1811,80,13,77,3,51,63,56,1,88,1", True),
         "1,1049,2,4680,3,15,57,63,62,1,36,1,51,73",
         _block_v2(900, 73), _label_v2(900, "O")),
        "¿O se queda? (si desaparece, el bucle no se paró en 3)",
    ),
    TriggerCase(
        "N", "control: el mismo bucle SIN 87 (item 14, grupos 64–66) → bloque N",
        ("1,1268,2,1200,3,15,36,1,51,64",
         *_loop(14, 64, 65, 66, False, 4800),
         "1,1049,2,4920,3,15,57,66,62,1,36,1,51,74",
         _block_v2(1500, 74), _label_v2(1500, "N")),
        "Al pasar por x ≈ 1200: ¿N desaparece o se queda?",
    ),
    TriggerCase(
        "P", "Override (139): item 15 += 5 (x=1950), Pickup item 15 = 2 con 139=1 (x=1980); "
             "Instant Count item 15 = 2 → Toggle → bloque P",
        ("1,1817,2,1950,3,15,36,1,80,15,77,5",
         "1,1817,2,1980,3,15,36,1,80,15,77,2,139,1",
         "1,1811,2,2010,3,15,36,1,80,15,77,2,51,67,56,1",
         "1,1049,2,5100,3,15,57,67,62,1,36,1,51,75",
         _block_v2(2250, 75), _label_v2(2250, "P")),
        "Al pasar por x ≈ 2000: ¿P desaparece (Override fija el valor) o se queda?",
    ),
    TriggerCase(
        "R", "control de P: Instant Count item 15 = 7 (lo que valdría si Override sumara) → bloque R",
        ("1,1811,2,2040,3,15,36,1,80,15,77,7,51,68,56,1",
         "1,1049,2,5130,3,15,57,68,62,1,36,1,51,76",
         _block_v2(2400, 76), _label_v2(2400, "R")),
        "¿R se queda? (si desaparece, Override sumó en vez de fijar)",
    ),
)

# --------------------------------------------------------------------------
# inject10 (GD 2.2): primer programa Brainfuck real
# --------------------------------------------------------------------------
# El ejemplo de gd-brainfuck-web (c = a + b con a = 3, b = 4, usando bucles y
# una celda temporal) traducido por bf_proposal con lo verificado en GD 2.2.
# El programa empieza solo (Spawn de entrada en x=45) y termina en ~1-2 s.
# Después, una fila de comprobaciones que el jugador activa al pasar: cada
# Instant Count «item = valor esperado» apaga su bloque. Controles: c > 7
# (no debe cumplirse) y un item que nadie usa = 0 (debe cumplirse siempre).
EXAMPLE_JSON = Path(__file__).resolve().parent.parent / "examples" / "gd-brainfuck-triggers.json"


def _check_case(letter: str, x: float, item: int, value: int, mode: int | None, n: int,
                meaning: str, expect: str) -> TriggerCase:
    spawned, block_group = 100 + n, 110 + n
    return TriggerCase(
        letter, f"comprobación: {meaning} → bloque {letter}",
        (_instant_count(x, item, value, spawned, mode),
         f"1,1049,2,{6000 + 30 * n:g},3,15,57,{spawned},62,1,36,1,51,{block_group}",
         _block_v2(x + 150, block_group), _label_v2(x + 150, letter)),
        f"Al pasar por x ≈ {x:g}: ¿{letter} desaparece o se queda? (esperado: {expect})",
    )


def _as_built_inject10():
    """Supuestos con los que se construyeron inject10/11: sin 87, creyendo que se repetía sin él."""
    from dataclasses import replace
    from .bf_proposal import Assumptions
    return replace(Assumptions.verified_gd22(), repeats_without_multi=True)


def brainfuck_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    proposal = propose(document, _as_built_inject10())
    if not proposal.ok:
        raise ValueError(f"la propuesta tiene bloqueos: {proposal.blockers}")
    return (
        TriggerCase("PROG", "programa c = a + b (ejemplo de la web) traducido por bf_proposal "
                            "(verified_gd22): Spawn de entrada + 51 triggers", tuple(proposal.objects),
                    "Nada visible: se ejecuta solo al empezar el nivel."),
        _check_case("A", 2400, 1, 3, None, 1, "item 1 (a) = 3", "desaparece"),
        _check_case("B", 2700, 2, 4, None, 2, "item 2 (b) = 4", "desaparece"),
        _check_case("C", 3000, 3, 7, None, 3, "item 3 (c) = 7", "desaparece"),
        _check_case("T", 3300, 4, 0, None, 4, "item 4 (tmp) = 0", "desaparece"),
        _check_case("X", 3600, 3, 7, 1, 5, "control: item 3 (c) > 7", "se queda"),
        _check_case("Z", 3900, 20, 0, None, 6, "control: item 20 (nadie lo usa) = 0", "desaparece"),
    )


# --------------------------------------------------------------------------
# inject11 (GD 2.2): diagnóstico del fallo de inject10
# --------------------------------------------------------------------------
# En inject10 solo b = 4 fue correcto: compatible con que el primer bucle
# (a → c, tmp) se detuvo o no salió. Dos copias del programa a la vez:
#   1. tick 0.02 s (como inject10), items 1–4 y grupos 1–21, con comprobaciones
#      de cuántas vueltas dio el primer bucle (a = 0/1/2, c = 3, tmp = 3);
#   2. tick 0.1 s (retardos × 5, como el bucle de inject9 N que funcionó),
#      items 31–34 y grupos 41–61, con las comprobaciones finales.
def remap_document(document: dict, item_offset: int, group_offset: int, delay_factor: float) -> dict:
    """Copia del JSON de la web con items, grupos y retardos desplazados (para dos programas a la vez)."""
    import copy
    doc = copy.deepcopy(document)
    doc["entryGroup"] += group_offset
    for cell in doc.get("items", []):
        cell["item"] += item_offset
    for group in doc.get("groups", []):
        group["id"] += group_offset
    for t in doc["triggers"]:
        t["group"] += group_offset
        if "item" in t:
            t["item"] += item_offset
        if t["type"] == "Spawn":
            t["target"] += group_offset
            if t.get("delay"):
                t["delay"] = round(t["delay"] * delay_factor, 6)
        if t["type"] == "Count" and t.get("spawn") is not None:
            t["spawn"] += group_offset
    return doc


def diagnostic_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    fast = propose(document, _as_built_inject10())
    slow = propose(remap_document(document, 30, 40, 5), _as_built_inject10(),
                   y=375, entry_x=75)
    for proposal in (fast, slow):
        if not proposal.ok:
            raise ValueError(f"la propuesta tiene bloqueos: {proposal.blockers}")
    return (
        TriggerCase("PROG1", "programa c = a + b, tick 0.02 s (como inject10), items 1–4, grupos 1–21",
                    tuple(fast.objects), "Nada visible."),
        TriggerCase("PROG2", "el mismo programa con tick 0.1 s (retardos × 5), items 31–34, grupos 41–61",
                    tuple(slow.objects), "Nada visible."),
        _check_case("a0", 2400, 1, 0, None, 1, "programa 1: a = 0 (el primer bucle dio 3 vueltas)", "?"),
        _check_case("a1", 2700, 1, 1, None, 2, "programa 1: a = 1 (2 vueltas)", "?"),
        _check_case("a2", 3000, 1, 2, None, 3, "programa 1: a = 2 (1 vuelta)", "?"),
        _check_case("c3", 3300, 3, 3, None, 4, "programa 1: c = 3", "?"),
        _check_case("t3", 3600, 4, 3, None, 5, "programa 1: tmp = 3", "?"),
        _check_case("A", 3900, 31, 3, None, 6, "programa 2 (lento): a = 3", "desaparece"),
        _check_case("B", 4200, 32, 4, None, 7, "programa 2: b = 4", "desaparece"),
        _check_case("C", 4500, 33, 7, None, 8, "programa 2: c = 7", "desaparece"),
        _check_case("T", 4800, 34, 0, None, 9, "programa 2: tmp = 0", "desaparece"),
        _check_case("Z", 5100, 20, 0, None, 10, "control: item 20 (nadie lo usa) = 0", "desaparece"),
    )


# --------------------------------------------------------------------------
# inject12 (GD 2.2): por qué el bucle de Brainfuck no se repite
# --------------------------------------------------------------------------
# inject11: el primer bucle del programa dio exactamente 1 vuelta (a = 2), con
# tick 0.02 s y con 0.1 s. El bucle N de inject9 (cuenta hacia arriba, «< 3 →
# cuerpo», triggers al final del nivel) sí se repitió. Cuatro bucles a la vez,
# todos con 0.1 s, que cambian de uno en uno las diferencias:
#   K0: réplica de N (control: debe funcionar).
#   K1: bucle de Brainfuck: item = 3 (Override), «> 0 → cuerpo», «= 0 → fin»
#       (sin 77), cuerpo −1 y Spawn → comprobación; lanzado por dos Spawn.
#   K2: K1 + el cuerpo lanza además un grupo de comprobación que no hace nada
#       (como las de desbordamiento de 8 bits).
#   K3: K1 con los triggers al principio del nivel (como el programa).
def _k_loop(n: int, x_trig: float, y: float, countdown: bool, extra: bool,
            multi: bool = False) -> tuple[str, ...]:
    item, check, body, done, dummy = 50 + n, 150 + 10 * n, 151 + 10 * n, 152 + 10 * n, 153 + 10 * n
    tail = "62,1,87,1" if multi else "62,1"
    def at(i: int, group: int, body_text: str) -> str:
        oid, rest = body_text.split(",", 1)
        return f"1,{oid},2,{x_trig + 30 * i:g},3,{y:g},57,{group},{tail},36,1,{rest}"
    if countdown:
        objs = [at(0, check, f"1811,80,{item},51,{body},56,1,88,1"),
                at(1, check, f"1811,80,{item},51,{done},56,1"),
                at(2, body, f"1817,80,{item},77,-1"),
                at(3, body, f"1268,51,{check},63,0.1")]
    else:
        objs = [at(0, body, f"1817,80,{item},77,1"),
                at(1, body, f"1268,51,{check},63,0.1"),
                at(2, check, f"1811,80,{item},77,3,51,{body},56,1,88,2"),
                at(3, check, f"1811,80,{item},77,3,51,{done},56,1")]
    if extra:
        objs += [at(4, body, f"1268,51,{dummy},63,0.1"),
                 at(5, dummy, f"1811,80,{item},77,255,51,{dummy + 1},56,1,88,1")]
    return tuple(objs)


def _k_case(letter: str, n: int, start_x: float, block_x: float, countdown: bool, extra: bool,
            near_start: bool, what: str, multi: bool = False) -> TriggerCase:
    item, check, body, done = 50 + n, 150 + 10 * n, 151 + 10 * n, 152 + 10 * n
    block_group = 190 + n
    # near_start: como en el programa, justo delante del jugador (en pantalla) mientras se ejecuta.
    x_trig, y = (start_x + 90, 435.0) if near_start else (4500.0 + 300 * n, 15)
    starters = [f"1,1268,2,{start_x + 30:g},3,15,36,1,51,{check if countdown else body}"]
    if countdown:
        starters.insert(0, f"1,1817,2,{start_x:g},3,15,36,1,80,{item},77,3,139,1")
    return TriggerCase(
        letter, what,
        (*starters, *_k_loop(n, x_trig, y, countdown, extra, multi),
         f"1,1049,2,{6200 + 30 * n:g},3,15,57,{done},62,1,36,1,51,{block_group}",
         _block_v2(block_x, block_group), _label_v2(block_x, letter)),
        f"¿{letter} desaparece o se queda?",
    )


CASES_V7: tuple[TriggerCase, ...] = (
    _k_case("K0", 0, 300, 2400, False, False, False,
            "réplica del bucle N de inject9 (cuenta hasta 3, triggers al final): control"),
    _k_case("K1", 1, 400, 2700, True, False, False,
            "bucle de Brainfuck: item = 3, «> 0 → cuerpo», «= 0 → fin», cuerpo −1 (triggers al final)"),
    _k_case("K2", 2, 500, 3000, True, True, False,
            "K1 + el cuerpo lanza otro grupo de comprobación que no hace nada"),
    _k_case("K3", 3, 600, 3300, True, False, True,
            "K1 con los triggers justo delante del jugador, en pantalla (como el programa)"),
    _check_case("Z", 3600, 20, 0, None, 9, "control: item 20 (nadie lo usa) = 0", "desaparece"),
)

# --------------------------------------------------------------------------
# inject13 (GD 2.2): ¿hace falta 87 para repetir?
# --------------------------------------------------------------------------
# inject9 se leyó como «N (sin 87) se repite, M (con 87) no»; inject10–12
# (todo sin 87) dan una sola vuelta, incluida la réplica de N. M estaba antes
# que N en el nivel: es posible que se intercambiaran al leerlos. Aquí, lado a
# lado: L0 = réplica de N sin 87, L1 = la misma con 87, L2 = bucle de
# Brainfuck con 87; y el programa c = a + b con 87 en todos sus triggers.
def multi_trigger_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import Assumptions, propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    proposal = propose(document, Assumptions.gd22_with_multi_trigger())
    if not proposal.ok:
        raise ValueError(f"la propuesta tiene bloqueos: {proposal.blockers}")
    return (
        TriggerCase("PROG", "programa c = a + b con 87 en todos sus triggers (tick 0.02 s)",
                    tuple(proposal.objects), "Nada visible."),
        _check_case("A", 2400, 1, 3, None, 1, "a = 3", "desaparece"),
        _check_case("B", 2700, 2, 4, None, 2, "b = 4", "desaparece"),
        _check_case("C", 3000, 3, 7, None, 3, "c = 7", "desaparece"),
        _check_case("T", 3300, 4, 0, None, 4, "tmp = 0", "desaparece"),
        _k_case("L0", 0, 300, 3750, False, False, False,
                "réplica de N (cuenta hasta 3) SIN 87"),
        _k_case("L1", 1, 400, 4050, False, False, False,
                "la misma réplica CON 87", multi=True),
        _k_case("L2", 2, 500, 4350, True, False, False,
                "bucle de Brainfuck (cuenta atrás desde 3) CON 87", multi=True),
        _check_case("Z", 4650, 20, 0, None, 9, "control: item 20 (nadie lo usa) = 0", "desaparece"),
    )


# --------------------------------------------------------------------------
# inject14 (GD 2.2): ¿solo se ejecuta un Spawn por grupo?
# --------------------------------------------------------------------------
# inject13: con 87, los bucles sueltos se repiten (L1, L2) pero el programa
# sigue fallando igual (solo b = 4). El cuerpo de cada bucle del programa
# lanza 4 grupos a la vez (tres comprobaciones de 8 bits y la vuelta al
# bucle); si GD ejecutara solo el primer Spawn, el modelo predice exactamente
# lo observado (a = 2, b = 4, c = 1, tmp = 1). Tres variantes con 87:
#   S1: el programa sin comprobaciones de 8 bits (un Spawn por cuerpo).
#   S2: el programa completo con la vuelta al bucle como PRIMER Spawn.
#   S3: el bucle L2 con un segundo Spawn en el cuerpo, antes de la vuelta.
WRAP_NOTES = ("Wrap 8 bits", "Desbordamiento", "Subdesbordamiento")


def strip_wrap(document: dict) -> dict:
    """Copia del JSON sin las comprobaciones de 8 bits (grupos y los Spawn que las lanzan)."""
    import copy
    doc = copy.deepcopy(document)
    wrap = {g["id"] for g in doc.get("groups", []) if str(g.get("note", "")).startswith(WRAP_NOTES)}
    doc["groups"] = [g for g in doc.get("groups", []) if g["id"] not in wrap]
    doc["triggers"] = [t for t in doc["triggers"]
                       if t["group"] not in wrap and not (t["type"] == "Spawn" and t["target"] in wrap)]
    return doc


def loop_back_first(document: dict) -> dict:
    """Copia del JSON con los Spawn de cada grupo ordenados por retardo descendente (la vuelta primero)."""
    import copy
    doc = copy.deepcopy(document)
    out, by_group = [], {}
    for t in doc["triggers"]:
        by_group.setdefault(t["group"], []).append(t)
    for group in dict.fromkeys(t["group"] for t in doc["triggers"]):
        ts = by_group[group]
        spawns = sorted((t for t in ts if t["type"] == "Spawn"), key=lambda t: -(t.get("delay") or 0))
        out += [t for t in ts if t["type"] != "Spawn"] + spawns
    doc["triggers"] = out
    return doc


def one_spawn_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import Assumptions, propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    gd22 = Assumptions.gd22_with_multi_trigger()
    s1 = propose(remap_document(strip_wrap(document), 30, 30, 1), gd22, y=315, entry_x=45)
    s2 = propose(remap_document(loop_back_first(document), 60, 60, 1), gd22, y=375, entry_x=75)
    for proposal in (s1, s2):
        if not proposal.ok:
            raise ValueError(f"la propuesta tiene bloqueos: {proposal.blockers}")
    item, check, body, done, dummy = 54, 190, 191, 192, 193
    tail = "62,1,87,1,36,1"
    s3 = (f"1,1817,2,600,3,15,36,1,80,{item},77,3,139,1",
          f"1,1268,2,630,3,15,36,1,51,{check}",
          f"1,1811,2,5700,3,15,57,{check},{tail},80,{item},51,{body},56,1,88,1",
          f"1,1811,2,5730,3,15,57,{check},{tail},80,{item},51,{done},56,1",
          f"1,1817,2,5760,3,15,57,{body},{tail},80,{item},77,-1",
          f"1,1268,2,5790,3,15,57,{body},{tail},51,{dummy},63,0.1",
          f"1,1268,2,5820,3,15,57,{body},{tail},51,{check},63,0.1",
          f"1,1811,2,5850,3,15,57,{dummy},{tail},80,{item},77,255,51,{dummy + 1},56,1,88,1",
          f"1,1049,2,6320,3,15,57,{done},62,1,36,1,51,194",
          _block_v2(3900, 194), _label_v2(3900, "S3"))
    return (
        TriggerCase("S1", "programa c = a + b con 87 y SIN comprobaciones de 8 bits "
                          "(items 31–34, grupos 31–51)", tuple(s1.objects), "Nada visible."),
        TriggerCase("S2", "programa completo con 87 y la vuelta al bucle como primer Spawn "
                          "(items 61–64, grupos 61–81)", tuple(s2.objects), "Nada visible."),
        _check_case("S1a", 2400, 31, 3, None, 1, "S1: a = 3", "desaparece si un Spawn por grupo es el problema"),
        _check_case("S1c", 2700, 33, 7, None, 2, "S1: c = 7", "ídem"),
        _check_case("S2a", 3000, 61, 3, None, 3, "S2: a = 3", "desaparece si solo cuenta el primer Spawn"),
        _check_case("S2c", 3300, 63, 7, None, 4, "S2: c = 7", "ídem"),
        TriggerCase("S3", "bucle L2 (cuenta atrás con 87) con otro Spawn en el cuerpo ANTES de la vuelta",
                    s3, "¿S3 desaparece? Si se queda, un segundo Spawn en el grupo impide la vuelta."),
        _check_case("Z", 4200, 20, 0, None, 9, "control: item 20 (nadie lo usa) = 0", "desaparece"),
    )


# --------------------------------------------------------------------------
# inject15 (GD 2.2): qué separa el bucle que funciona (S3 = L2) del programa
# --------------------------------------------------------------------------
# inject14: S3 (dos Spawn en el cuerpo) se repite; S1 (un Spawn) falla. Cada
# V cambia UNA cosa respecto a V0 (= L2: cuenta atrás desde 3 con 87, vuelta
# 0.1 s, triggers al final, entrada por contacto, un Pickup en el cuerpo).
# El bloque de cada V desaparece si el bucle llega a 0. P es S1 con los
# retardos × 2.5 (vuelta 0.1 s).
V_TAIL = "62,1,87,1,36,1"


def _v_case(letter: str, n: int, block_x: float, what: str, delay: float = 0.1,
            near: bool = False, pickups: int = 1, setup: bool = False,
            start_x: float | None = None) -> TriggerCase:
    item, check, body, done, setup_g = 55 + n, 200 + 10 * n, 201 + 10 * n, 202 + 10 * n, 203 + 10 * n
    block_group = 260 + n
    x0, y = (105.0, 435.0) if near else (4830.0 + 200 * n, 15.0)
    parts = [(check, f"1811,80,{item},51,{body},56,1,88,1"),
             (check, f"1811,80,{item},51,{done},56,1"),
             (body, f"1817,80,{item},77,-1"),
             *[(body, f"1817,80,{65 + 2 * n + k},77,1") for k in range(pickups - 1)],
             (body, f"1268,51,{check},63,{delay:g}")]
    start_x = 150 + 60 * n if start_x is None else start_x
    if setup:
        parts += [(setup_g, f"1817,80,{item},77,3,139,1"), (setup_g, f"1268,51,{check},63,0.02")]
        starters = [f"1,1268,2,{start_x:g},3,15,36,1,51,{setup_g}"]
    else:
        starters = [f"1,1817,2,{start_x:g},3,15,36,1,80,{item},77,3,139,1",
                    f"1,1268,2,{start_x + 30:g},3,15,36,1,51,{check}"]
    loop = []
    for i, (group, text) in enumerate(parts):
        oid, rest = text.split(",", 1)
        loop.append(f"1,{oid},2,{x0 + 30 * i:g},3,{y:g},57,{group},{V_TAIL},{rest}")
    return TriggerCase(
        letter, what,
        (*starters, *loop,
         f"1,1049,2,{6200 + 30 * n:g},3,15,57,{done},62,1,36,1,51,{block_group}",
         _block_v2(block_x, block_group), _label_v2(block_x, letter)),
        f"¿{letter} desaparece (o ya no está al llegar) o se queda?",
    )


def isolate_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import Assumptions, propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    p = propose(remap_document(strip_wrap(document), 80, 140, 2.5),
                Assumptions.gd22_with_multi_trigger(), y=315, entry_x=45)
    if not p.ok:
        raise ValueError(f"la propuesta tiene bloqueos: {p.blockers}")
    return (
        _v_case("V0", 0, 2400, "control: L2/S3 (vuelta 0.1 s, triggers al final, entrada por contacto)"),
        _v_case("V1", 1, 2700, "V0 con la vuelta a 0.04 s (como el programa)", delay=0.04),
        _v_case("V2", 2, 3000, "V0 con la vuelta a 0.02 s", delay=0.02),
        _v_case("V3", 3, 3300, "V0 con los triggers al principio del nivel (x 105, y 435)", near=True),
        _v_case("V4", 4, 3600, "V0 con 3 Pickup en el cuerpo (como el programa)", pickups=3),
        _v_case("V5", 5, 3900, "V0 con entrada por grupo de preparación (Pickup Override + Spawn 0.02 s)",
                setup=True),
        TriggerCase("P", "programa S1 con retardos × 2.5 (vuelta 0.1 s; items 81–84, grupos 141–161)",
                    tuple(p.objects), "Nada visible."),
        _check_case("Pa", 4050, 81, 3, None, 1, "P: a = 3", "desaparece si el retardo era el problema"),
        _check_case("Pc", 4350, 83, 7, None, 2, "P: c = 7", "ídem"),
        _check_case("Z", 4650, 20, 0, None, 9, "control: item 20 (nadie lo usa) = 0", "desaparece"),
    )


# --------------------------------------------------------------------------
# inject16 (GD 2.2): leer los valores del programa con contadores
# --------------------------------------------------------------------------
# inject15: V0–V5 se repiten (cada diferencia por separado no rompe el bucle)
# y el programa falla también a 0.1 s. Lo de inject13 (a = 2, c = 1, tmp = 1)
# era la predicción de un modelo, no una observación: con 87 no se ha visto
# nunca el estado real. Aquí se muestra con objetos 1615 (contador; visto en
# 7 niveles reales con 80 = item, SIN verificar jugando: K lo comprueba).
#   S: programa S1 tal cual (vuelta 0.04 s), items 31–34.
#   P: programa S1 con retardos × 2.5 (vuelta 0.1 s), items 81–84.
#   V6: V0 con todas las diferencias juntas; V7: V0 con la entrada en x = 50.
COUNTER_Y = 105


def _counter(x: float, item: int, label: str) -> tuple[str, str]:
    return f"1,1615,2,{x:g},3,{COUNTER_Y},80,{item}", _label_v2(x, label)


def counter_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import Assumptions, propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    gd22 = Assumptions.gd22_with_multi_trigger()
    s = propose(remap_document(strip_wrap(document), 30, 30, 1), gd22, y=375, entry_x=75)
    p = propose(remap_document(strip_wrap(document), 80, 140, 2.5), gd22, y=315, entry_x=45)
    for proposal in (s, p):
        if not proposal.ok:
            raise ValueError(f"la propuesta tiene bloqueos: {proposal.blockers}")
    names = ("a", "b", "c", "t")
    labels = ([(31 + i, "S" + names[i]) for i in range(4)] + [(81 + i, "P" + names[i]) for i in range(4)]
              + [(61, "V6"), (62, "V7"), (21, "K")])
    counters = tuple(o for i, (item, label) in enumerate(labels) for o in _counter(3450 + 150 * i, item, label))
    return (
        TriggerCase("S", "programa S1 tal cual (vuelta 0.04 s; items 31–34, grupos 31–51)",
                    tuple(s.objects), "Nada visible."),
        TriggerCase("P", "programa S1 con retardos × 2.5 (vuelta 0.1 s; items 81–84, grupos 141–161)",
                    tuple(p.objects), "Nada visible."),
        _v_case("V6", 6, 2400, "V0 con todo junto: entrada por grupo de preparación, triggers al "
                "principio, 3 Pickup, vuelta 0.04 s", delay=0.04, near=True, pickups=3, setup=True),
        _v_case("V7", 7, 2700, "V0 con la entrada justo al empezar el nivel (x = 50 y 80)", start_x=50),
        _check_case("Z", 3000, 20, 0, None, 9, "control: item 20 (nadie lo usa) = 0", "desaparece"),
        TriggerCase("K", "control del contador: Pickup item 21 = 5 (Override) al pasar por x = 600",
                    ("1,1817,2,600,3,15,36,1,80,21,77,5,139,1",), "El contador K debe mostrar 5."),
        TriggerCase("CNT", "contadores (1615, 80 = item) de x = 3450 a 4950: Sa Sb Sc St Pa Pb Pc Pt V6 V7 K",
                    counters, "Anota el número de cada contador (y si cambia mientras lo miras). "
                    "Esperado: Sa 3, Sb 4, Sc 7, St 0, Pa 3, Pb 4, Pc 7, Pt 0, V6 0, V7 0, K 5."),
    )


# --------------------------------------------------------------------------
# inject17 (GD 2.2): corrección «salida primero y diferida»
# --------------------------------------------------------------------------
# inject16 (a = 1, b = 4, tmp = 2, c sube ~1 por vuelta) lo reproduce exactamente
# un modelo: el Activate Group del Instant Count ejecuta el grupo EN EL ACTO
# (antes del siguiente trigger del grupo) y un Spawn con retardo pendiente que
# se reactiva reinicia la espera. En la última vuelta el cuerpo pone a = 0 y el
# «a = 0 → salir» que va detrás sale con el bucle aún vivo.
# Corrección: en cada comprobación de bucle, «= 0 → salir» va PRIMERO y su
# salida pasa por un Spawn con retardo (grupo trampolín), así las dos
# comprobaciones ven el mismo valor. reorder_only: solo el orden (el modelo
# predice que no basta en este programa).
def defer_exits(document: dict, delay: float = 0.02, reorder_only: bool = False) -> dict:
    """Alias de bf_proposal.defer_loop_exits (la corrección vive en el conversor)."""
    from .bf_proposal import defer_loop_exits
    return defer_loop_exits(document, delay, reorder_only)


def fix_cases() -> tuple[TriggerCase, ...]:
    import json
    from .bf_proposal import Assumptions, propose
    document = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    gd22 = Assumptions.gd22_with_multi_trigger()
    f = propose(remap_document(defer_exits(strip_wrap(document)), 30, 30, 1), gd22, y=315, entry_x=45)
    g = propose(remap_document(defer_exits(document), 60, 60, 1), gd22, y=375, entry_x=75)
    h = propose(remap_document(defer_exits(strip_wrap(document), reorder_only=True), 80, 140, 1), gd22,
                y=435, entry_x=105)
    for proposal in (f, g, h):
        if not proposal.ok:
            raise ValueError(f"la propuesta tiene bloqueos: {proposal.blockers}")
    names = ("a", "b", "c", "t")
    labels = ([(31 + i, "F" + names[i]) for i in range(4)] + [(61 + i, "G" + names[i]) for i in range(4)]
              + [(81 + i, "H" + names[i]) for i in range(4)] + [(21, "K")])
    counters = tuple(o for i, (item, label) in enumerate(labels) for o in _counter(2400 + 150 * i, item, label))
    return (
        TriggerCase("F", "programa sin comprobaciones de 8 bits + salida primero y diferida "
                         "(items 31–34)", tuple(f.objects), "Nada visible."),
        TriggerCase("G", "programa COMPLETO (con 8 bits) + salida primero y diferida (items 61–64)",
                    tuple(g.objects), "Nada visible."),
        TriggerCase("H", "programa sin 8 bits, solo salida primero, sin diferir (items 81–84)",
                    tuple(h.objects), "Nada visible."),
        TriggerCase("K", "control del contador: Pickup item 21 = 5 (Override) al pasar por x = 2100",
                    ("1,1817,2,2100,3,15,36,1,80,21,77,5,139,1",), "El contador K debe mostrar 5."),
        TriggerCase("CNT", "contadores de x = 2400 a 4200: Fa Fb Fc Ft Ga Gb Gc Gt Ha Hb Hc Ht K",
                    counters, "Anota cada número y si cambia. Esperado si la corrección funciona: "
                    "F y G = 3, 4, 7, 0; K = 5."),
    )


# --------------------------------------------------------------------------
# inject18 (GD 2.2): de principio a fin con la app
# --------------------------------------------------------------------------
# El programa lo importa `dat_cli import-bf` (el mismo código que la app) en una
# copia; esta batería solo añade los contadores de las celdas (items 1–4) y el
# control K. Esperado: a 3, b 4, c 7, t 0, K 5.
CASES_V13: tuple[TriggerCase, ...] = (
    TriggerCase("K", "control del contador: Pickup item 21 = 5 (Override) al pasar por x = 2100",
                ("1,1817,2,2100,3,15,36,1,80,21,77,5,139,1",), "El contador K debe mostrar 5."),
    TriggerCase("CNT", "contadores de x = 2400 a 3000: a b c t K (items 1, 2, 3, 4, 21)",
                tuple(o for i, (item, label) in enumerate(((1, "a"), (2, "b"), (3, "c"), (4, "t"), (21, "K")))
                      for o in _counter(2400 + 150 * i, item, label)),
                "Anota cada número. Esperado: a 3, b 4, c 7, t 0, K 5."),
)


# --------------------------------------------------------------------------
# inject19 (GD 2.2): tres programas de la web importados con la app
# --------------------------------------------------------------------------
# JSON exportados con el código de gd-brainfuck-web (compile + translate, como su
# página): multiplicación con bucles anidados (items 1–3), desbordamiento de 8 bits
# (items 11–12) y un if/else en pseudocódigo (items 21–22). Esta batería solo pone
# los contadores y el control K (item 90); los programas los importa dat_cli.
INJECT19_COUNTERS = ((1, "M0"), (2, "M1"), (3, "M2"), (11, "W0"), (12, "W1"), (21, "X"), (22, "Y"), (90, "K"))
CASES_V14: tuple[TriggerCase, ...] = (
    TriggerCase("K", "control del contador: Pickup item 90 = 5 (Override) al pasar por x = 2100",
                ("1,1817,2,2100,3,15,36,1,80,90,77,5,139,1",), "El contador K debe mostrar 5."),
    TriggerCase("CNT", "contadores de x = 2400 a 3450: M0 M1 M2 W0 W1 X Y K",
                tuple(o for i, (item, label) in enumerate(INJECT19_COUNTERS)
                      for o in _counter(2400 + 150 * i, item, label)),
                "Anota cada número. Esperado: M0 0, M1 0, M2 12, W0 255, W1 4, X 1, Y 7, K 5."),
)


SUITES = {"inject5": CASES, "inject6": CASES_V2, "inject8": CASES_V3, "inject9": CASES_V4,
          "inject12": CASES_V7, "inject18": CASES_V13,
          "inject19": CASES_V14}
try:
    CASES_V5 = brainfuck_cases()
    SUITES["inject10"] = CASES_V5
    CASES_V6 = diagnostic_cases()
    SUITES["inject11"] = CASES_V6
    CASES_V8 = multi_trigger_cases()
    SUITES["inject13"] = CASES_V8
    CASES_V9 = one_spawn_cases()
    SUITES["inject14"] = CASES_V9
    CASES_V10 = isolate_cases()
    SUITES["inject15"] = CASES_V10
    CASES_V11 = counter_cases()
    SUITES["inject16"] = CASES_V11
    CASES_V12 = fix_cases()
    SUITES["inject17"] = CASES_V12
except (OSError, ValueError):  # sin el ejemplo de la web no hay baterías inject10/11
    CASES_V5 = CASES_V6 = CASES_V8 = CASES_V9 = CASES_V10 = CASES_V11 = CASES_V12 = ()


def all_objects(cases: tuple[TriggerCase, ...] = CASES) -> list[str]:
    return [raw for case in cases for raw in case.objects]


def report(build_sha: str, output: Path, input_path: Path, input_sha: str, slot: str,
           checks: list[Check], commit: str, cases: tuple[TriggerCase, ...] = CASES,
           title: str = "inject5") -> str:
    ok = all(c.ok for c in checks)
    lines = [
        f"# Prueba mínima de triggers ({title})", "",
        f"- Fecha: {_dt.datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- Código: commit `{commit}`" if commit else "- Código: (sin indicar)",
        f"- Entrada (copia): `{input_path}` · SHA-256 `{input_sha}`",
        f"- Salida: `{output}` · SHA-256 `{build_sha}`",
        f"- Nivel: `{slot}` · objetos: {len(all_objects(cases))}",
        "", "## Comprobaciones automáticas", "", "| Resultado | Comprobación |", "|---|---|",
        *[f"| {'OK' if c.ok else 'FALLO'} | {c.text} |" for c in checks],
        "", f"**Resultado: {'VÁLIDO' if ok else 'NO VÁLIDO'}** ({sum(c.ok for c in checks)}/{len(checks)})",
        "", "## Casos (anota «Observado» jugando el nivel desde el principio)", "",
        "| Caso | Qué se prueba | Objetos (texto exacto) | Qué mirar | Observado |", "|---|---|---|---|---|",
    ]
    for case in cases:
        objs = "<br>".join(f"`{o}`" for o in case.objects if not o.startswith("1,914,"))
        lines.append(f"| {case.name} | {case.tests} | {objs} | {case.look} | |")
    lines += [
        "", "Cada bloque lleva encima una etiqueta de texto con su letra.",
        "", "## Después de jugar", "",
        "No hace falta guardar el nivel. Si se abre en el editor, conviene comprobar en",
        "Edit Object de cada trigger que los campos coinciden con la tabla (grupo objetivo,",
        "Item ID, Count, Move X/Y, tiempo, Spawn Triggered…).",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba mínima de triggers")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--input", type=Path, required=True)
    b.add_argument("--target-level", required=True)
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--report", type=Path, required=True)
    b.add_argument("--commit", default="")
    b.add_argument("--suite", choices=sorted(SUITES), default="inject5")
    args = parser.parse_args(argv)
    cases = SUITES[args.suite]
    if args.output.exists():
        print(f"Error: {args.output} ya existe; no se sobrescribe")
        return 1
    input_sha = sha256_file(args.input)
    input_bytes = args.input.read_bytes()
    try:
        _ws, slot, objects, path, sha = build_objects_test(args.input, args.target_level,
                                                           all_objects(cases), args.output)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    checks = verify_build(input_bytes, args.output.read_bytes(), slot, objects)
    checks.append(Check(sha256_file(args.input) == input_sha, "la entrada no ha cambiado (SHA-256)"))
    text = report(sha, path, args.input, input_sha, slot, checks, args.commit, cases, args.suite)
    args.report.write_text(text, encoding="utf-8")
    Path(str(args.output) + ".sha256").write_text(f"{sha}  {args.output.name}\n", encoding="utf-8")
    print(text)
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
