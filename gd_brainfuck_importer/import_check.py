"""Prueba de importación de varios objetos y comparación con la evidencia de GD.

Idea de la prueba: no se inventa ningún objeto. Se toman objetos REALES de
un nivel creado con Geometry Dash (uno por cada propiedad que se quiere
comprobar), se copian tal cual a un nivel de prueba y solo se cambia su
posición (claves 2 y 3) para colocarlos en una cuadrícula conocida.

Después, en el juego, se abre el nivel y se guarda («Save and Exit»): GD
vuelve a escribir los objetos con su propio serializador. ``compare_evidence``
compara objeto a objeto lo que escribimos con lo que GD escribió.

Uso:
    python -m gd_brainfuck_importer.import_check build \
        --input COPIA.dat --target-level "BF IMPORT TEST 21" \
        --source-level "Future Funk 2" --output output/X.dat --report output/X.report.md
    python -m gd_brainfuck_importer.import_check compare \
        --expected output/X.dat --evidence output/after_X.dat \
        --target-level "BF IMPORT TEST 21" --report output/after_X.report.md
"""

from __future__ import annotations

import argparse
import datetime
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

from .gd_keys import KEYS, KEY_X, KEY_Y, OBSERVED, is_trigger
from .level_codec import decode_k4_text
from .level_objects import LevelObject, format_number
from .object_importer import POSITION_AT, ImportOptions
from .safe_io import sha256_file
from .save_file import LevelEntry, SaveFile, sha256_bytes
from .save_format import GD_XML_DECLARATION, decode_save_bytes
from .workspace import Workspace

# Claves que no se aceptan en los objetos de muestra: referencias a otros
# objetos o comportamiento de trigger (fuera del alcance de esta prueba).
EXCLUDED_KEYS = frozenset({"51", "71", "36", "80"})
# ID 31 = punto de inicio (Start Pos): se excluye para no alterar el inicio.
EXCLUDED_OBJECT_IDS = frozenset({"31"})

# Objeto de control: el mismo bloque que GD 2.1 ya cargó correctamente en la
# prueba inject2 (verificado en el juego). Se coloca el primero.
CONTROL_OBJECT = "1,1,2,0,3,0"
CONTROL_LABEL = "control: bloque básico (aceptado por GD en inject2)"


@dataclass(frozen=True)
class Feature:
    name: str
    description: str
    keys: tuple[str, ...]
    predicate: Callable[[LevelObject], bool]


def _has(*keys: str) -> Callable[[LevelObject], bool]:
    return lambda obj: all(obj.get(k) not in (None, "") for k in keys)


FEATURES: tuple[Feature, ...] = (
    Feature("bloque básico", "objeto 1 sin más propiedades que ID y posición", ("1",),
            lambda o: o.object_id == "1" and set(o.keys()) <= {"1", "2", "3"}),
    Feature("rotación y escala", "valores de 6 y 32", ("6", "32"), _has("6", "32")),
    Feature("varios grupos", "lista de grupos con '.' en 57", ("57",),
            lambda o: "." in (o.get("57") or "")),
    Feature("dos canales de color", "21 y 22", ("21", "22"), _has("21", "22")),
    Feature("HSV", "41/43 (cadena con separadores 'a')", ("41", "43"), _has("41", "43")),
    Feature("volteo X", "clave 4", ("4",), _has("4")),
    Feature("volteo Y", "clave 5", ("5",), _has("5")),
    Feature("capas", "20, 24 y 25", ("20", "24", "25"), _has("20", "24", "25")),
    Feature("capa de editor 2", "clave 61", ("61",), _has("61")),
    Feature("texto", "objeto 914 con texto en base64 (31)", ("31",),
            lambda o: o.object_id == "914" and bool(o.get("31"))),
    Feature("claves 103/108", "significado desconocido", ("103", "108"), _has("103", "108")),
)


def eligible(obj: LevelObject) -> bool:
    if is_trigger(obj.object_id) or obj.object_id in EXCLUDED_OBJECT_IDS:
        return False
    if obj.leftover is not None:
        return False
    keys = obj.keys()
    if len(keys) != len(set(keys)):
        return False
    return not (EXCLUDED_KEYS & set(keys)) and obj.x is not None and obj.y is not None


@dataclass(frozen=True)
class Pick:
    feature: Feature | None
    obj: LevelObject


def pick_sample(objects: Sequence[LevelObject], features: Sequence[Feature] = FEATURES) -> tuple[list[Pick], list[str]]:
    """Primer objeto elegible (por orden en el nivel) para cada propiedad.

    Un mismo objeto no se elige dos veces. Devuelve también las propiedades
    para las que no se encontró ningún objeto.
    """
    used: set[int] = set()
    picks: list[Pick] = []
    missing: list[str] = []
    candidates = [o for o in objects if eligible(o)]
    for feature in features:
        found = next((o for o in candidates if o.index not in used and feature.predicate(o)), None)
        if found is None:
            missing.append(feature.name)
            continue
        used.add(found.index)
        picks.append(Pick(feature, found))
    return picks, missing


def grid_positions(count: int, start_x: float = 165, y: float = 105, step: float = 120,
                   half_offset_every: int = 4) -> list[tuple[float, float]]:
    """Posiciones en fila. Cada ``half_offset_every`` objetos se suma 7.5 a X
    para comprobar valores con decimales (GD usa medias casillas: 247.5…)."""
    positions = []
    for i in range(count):
        x = start_x + i * step
        if half_offset_every and i % half_offset_every == half_offset_every - 1:
            x += 7.5
        positions.append((x, y))
    return positions


def expected_object(obj: LevelObject, x: float, y: float) -> LevelObject:
    new = obj.copy()
    new.set(KEY_X, format_number(x))
    new.set(KEY_Y, format_number(y))
    return new


# --------------------------------------------------------------------------
# Construcción
# --------------------------------------------------------------------------

@dataclass
class BuildResult:
    ws: Workspace
    target_slot: str
    source_name: str
    picks: list[Pick]
    missing: list[str]
    positions: list[tuple[float, float]]
    expected: list[LevelObject]
    output: Path
    output_sha256: str


def _single(save: SaveFile, name: str) -> LevelEntry:
    matches = save.find_by_name(name)
    if len(matches) != 1:
        raise ValueError(f"Se esperaba exactamente un nivel «{name}» y hay {len(matches)}")
    return matches[0]


def build_sample_import(
    input_path: Path,
    target_level: str,
    source_level: str,
    output: Path,
    picks_limit: int | None = None,
    include_control: bool = True,
) -> BuildResult:
    ws = Workspace.open(input_path)
    target = _single(ws.save, target_level)
    if target.content().objects:
        raise ValueError(f"El nivel «{target_level}» ya tiene objetos; usa un nivel vacío")
    source = _single(ws.save, source_level)
    from .level_objects import parse_objects
    source_objects = parse_objects(source.content())

    picks, missing = pick_sample(source_objects)
    if picks_limit:
        picks = picks[:picks_limit]
    if not picks:
        raise ValueError("No se encontró ningún objeto de muestra")

    # (lista de objetos de origen, índice) por cada objeto a importar.
    sources: list[tuple[list[LevelObject], int]] = []
    if include_control:
        control = LevelObject.parse(CONTROL_OBJECT, index=0)
        control_pick = Pick(Feature(CONTROL_LABEL, "objeto 1 solo con ID y posición", ("1",),
                                    lambda o: True), control)
        picks = [control_pick] + picks
        sources.append(([control], 0))
        missing = [m for m in missing if m != "bloque básico"]
    sources += [(source_objects, pick.obj.index) for pick in picks[len(sources):]]
    positions = grid_positions(len(picks))

    # Se usa el flujo normal de importación, un objeto cada vez, con
    # «colocar en (x, y)»: así cada objeto queda exactamente donde se indica.
    # remap_links=False: al importar objeto a objeto, la renumeración de
    # enlaces (108) separaría objetos que comparten enlace en el origen; el
    # nivel de destino está vacío, así que no puede haber conflictos.
    expected = []
    for pick, (objects, index), (x, y) in zip(picks, sources, positions):
        plan = ws.plan_objects(objects, [index], target.slot,
                               ImportOptions(include_dependencies=False, remap_links=False,
                                             position_mode=POSITION_AT, x=x, y=y))
        if plan.count != 1:
            raise ValueError(f"El plan del objeto {pick.obj.index} tiene {plan.count} objetos")
        ws.apply_objects(plan, target.slot)
        expected.append(expected_object(pick.obj, x, y))

    result = ws.save_copy(output)
    return BuildResult(ws, target.slot, source_level, picks, missing, positions, expected,
                       result.path, result.sha256)


# --------------------------------------------------------------------------
# Verificación
# --------------------------------------------------------------------------

@dataclass
class Check:
    ok: bool
    text: str


def verify_build(input_bytes: bytes, output_bytes: bytes, target_slot: str,
                 expected: Sequence[LevelObject]) -> list[Check]:
    checks: list[Check] = []

    def check(ok, text):
        checks.append(Check(bool(ok), text))

    dec_in, dec_out = decode_save_bytes(input_bytes), decode_save_bytes(output_bytes)
    s_in, s_out = SaveFile.from_bytes(input_bytes), SaveFile.from_bytes(output_bytes)
    check(True, "el archivo generado se vuelve a leer")
    check(dec_out.format.native, f"formato nativo de GD ({dec_out.format.describe()})")
    check(dec_out.format.xml_declaration == GD_XML_DECLARATION, "cabecera XML igual que la de GD")
    check(s_out.names() == s_in.names(), f"mismos niveles en el mismo orden ({len(s_in.levels())})")

    for entry in s_in.levels():
        if entry.slot == target_slot:
            continue
        other = s_out.level(entry.slot)
        check(ET.tostring(other.element) == ET.tostring(entry.element),
              f"«{entry.name}» ({entry.slot}) idéntico byte a byte")

    t_in, t_out = s_in.level(target_slot), s_out.level(target_slot)
    check(t_out.metadata() == t_in.metadata(), "metadatos del nivel de prueba sin cambios")
    c_in, c_out = t_in.content(), t_out.content()
    check(c_out.editor_data == c_in.editor_data, "datos del editor del nivel de prueba sin cambios")
    written = c_out.objects
    check(len(written) == len(expected), f"número de objetos: {len(written)} (esperados {len(expected)})")
    check(written == [o.serialize() for o in expected], "objetos idénticos y en el mismo orden que el plan")
    check(decode_k4_text(t_out.raw_k4) == decode_k4_text(t_in.raw_k4)
          + "".join(o.serialize() + ";" for o in expected),
          "texto del nivel = original + objetos separados por ';'")
    body_ok = dec_out.xml.replace(t_out.raw_k4.encode(), t_in.raw_k4.encode()) == dec_in.xml
    check(body_ok, "XML completo idéntico al original salvo el k4 del nivel de prueba")
    return checks


# --------------------------------------------------------------------------
# Comparación con la evidencia que escribe GD
# --------------------------------------------------------------------------

@dataclass
class ObjectComparison:
    position: int
    expected: LevelObject
    found: LevelObject | None
    added: dict[str, str] = field(default_factory=dict)
    removed: dict[str, str] = field(default_factory=dict)
    changed: dict[str, tuple[str, str]] = field(default_factory=dict)
    order_same: bool = True

    @property
    def identical_text(self) -> bool:
        return self.found is not None and self.found.serialize() == self.expected.serialize()

    @property
    def same_properties(self) -> bool:
        return self.found is not None and not (self.added or self.removed or self.changed)

    @property
    def normalized(self) -> dict[str, tuple[str, str]]:
        """Cambios que solo son de escritura del número (105 → 105.0)."""
        return {k: v for k, v in self.changed.items() if _numeric_equal(*v)}

    @property
    def equivalent(self) -> bool:
        """Mismas propiedades salvo normalizaciones numéricas."""
        return (self.found is not None and not (self.added or self.removed)
                and len(self.normalized) == len(self.changed))


def _numeric_equal(a: str, b: str) -> bool:
    try:
        return float(a) == float(b)
    except ValueError:
        return False


def _same_place(a: LevelObject, b: LevelObject) -> bool:
    return (a.object_id == b.object_id
            and _numeric_equal(a.get(KEY_X, ""), b.get(KEY_X, ""))
            and _numeric_equal(a.get(KEY_Y, ""), b.get(KEY_Y, "")))


def _shared_pairs(a: LevelObject, b: LevelObject) -> int:
    return len(set(a.pairs) & set(b.pairs))


def compare_objects(expected: Sequence[LevelObject], found: Sequence[LevelObject]) -> tuple[list[ObjectComparison], list[LevelObject]]:
    """Empareja y compara propiedades. Devuelve los sobrantes.

    1.º texto idéntico; 2.º mismo (ID, X, Y), eligiendo el candidato con más
    pares clave/valor en común (evita cruces si hay objetos repetidos).
    """
    pool = list(found)
    matches: dict[int, LevelObject] = {}
    for position, exp in enumerate(expected):
        text = exp.serialize()
        for candidate in pool:
            if candidate.serialize() == text:
                matches[position] = candidate
                pool.remove(candidate)
                break
    for position, exp in enumerate(expected):
        if position in matches:
            continue
        candidates = [c for c in pool if _same_place(c, exp)]
        if candidates:
            best = max(candidates, key=lambda c: _shared_pairs(c, exp))
            matches[position] = best
            pool.remove(best)

    result = []
    for position, exp in enumerate(expected):
        match = matches.get(position)
        comparison = ObjectComparison(position, exp, match)
        if match is not None:
            e, f = dict(exp.pairs), dict(match.pairs)
            comparison.added = {k: f[k] for k in f if k not in e}
            comparison.removed = {k: e[k] for k in e if k not in f}
            comparison.changed = {k: (e[k], f[k]) for k in e if k in f and e[k] != f[k]}
            common = [k for k in exp.keys() if k in f]
            comparison.order_same = common == [k for k in match.keys() if k in e]
        result.append(comparison)
    return result, pool


# Orden observado al guardar en GD 2.1: objetos agrupados por secciones de
# 100 unidades de X (truncando hacia cero) y, dentro de cada sección, en el
# orden en que estaban. Evidencia: Future Funk 2 cumple esto con 0
# excepciones (y no con 95 ni 105); inject4 también. Es una observación del
# formato, no una regla documentada de GD.
GD_SECTION_WIDTH = 100.0


def section_order(objects: Sequence[LevelObject], width: float = GD_SECTION_WIDTH) -> list[LevelObject]:
    def section(obj: LevelObject) -> int:
        try:
            return int(float(obj.get(KEY_X, "0")) / width)
        except ValueError:
            return 0
    return sorted(objects, key=section)  # sorted es estable


def describe_order(comparisons: Sequence[ObjectComparison]) -> dict:
    """Clasifica el orden de los objetos emparejados en la evidencia."""
    pairs = [c for c in comparisons if c.found is not None]
    by_evidence = sorted(pairs, key=lambda c: c.found.index)
    evidence_positions = [c.position for c in by_evidence]
    expected_positions = [c.position for c in pairs]
    exp_by_obj = {id(c.expected): c.position for c in pairs}
    sectioned = [exp_by_obj[id(o)] for o in section_order([c.expected for c in pairs])]
    moved = [p for rank, p in enumerate(evidence_positions) if expected_positions[rank] != p]
    return {
        "same": evidence_positions == expected_positions,
        "sections": evidence_positions == sectioned,
        "moved": len(moved),
        "evidence_positions": evidence_positions,
    }


def _editor_pairs(editor_data: str) -> dict[str, str]:
    parts = editor_data.split(",")
    return dict(zip(parts[0::2], parts[1::2]))


def _color_entries(value: str) -> dict[str, str]:
    """Entradas de kS38 separadas por '|', indexadas por su clave 6 (canal, hipótesis)."""
    entries = {}
    for i, entry in enumerate(e for e in value.split("|") if e):
        items = entry.split("_")
        fields = dict(zip(items[0::2], items[1::2]))
        entries[fields.get("6", f"#{i}")] = entry
    return entries


def diff_editor_data(expected: str, found: str) -> dict:
    a, b = _editor_pairs(expected), _editor_pairs(found)
    result = {
        "added": {k: b[k] for k in b if k not in a},
        "removed": {k: a[k] for k in a if k not in b},
        "changed": {k: (a[k], b[k]) for k in a if k in b and a[k] != b[k] and k != "kS38"},
        "channels": {},
    }
    if a.get("kS38") != b.get("kS38"):
        ca, cb = _color_entries(a.get("kS38", "")), _color_entries(b.get("kS38", ""))
        result["channels"] = {
            "added": {k: cb[k] for k in cb if k not in ca},
            "removed": {k: ca[k] for k in ca if k not in cb},
            "changed": {k: (ca[k], cb[k]) for k in ca if k in cb and ca[k] != cb[k]},
        }
    return result


def possible_matches(comparisons: Sequence[ObjectComparison], extra: Sequence[LevelObject]) -> list[tuple[int, LevelObject]]:
    """Objetos no encontrados ↔ sobrantes con el mismo ID (NO cuentan como encontrados)."""
    pool = list(extra)
    result = []
    for c in comparisons:
        if c.found is not None:
            continue
        same_id = [o for o in pool if o.object_id == c.expected.object_id]
        if same_id:
            best = max(same_id, key=lambda o: _shared_pairs(o, c.expected))
            pool.remove(best)
            result.append((c.position, best))
    return result


def compare_evidence(expected_path: Path, evidence_path: Path, target_level: str) -> dict:
    expected_save = SaveFile.load(expected_path)
    evidence_save = SaveFile.load(evidence_path)
    from .level_objects import parse_objects
    exp_entry = _single(expected_save, target_level)
    ev_entry = _single(evidence_save, target_level)
    expected = parse_objects(exp_entry.content())
    found = parse_objects(ev_entry.content())
    comparisons, extra = compare_objects(expected, found)
    others = []
    for entry in expected_save.levels():
        if entry.name == target_level:
            continue
        twins = evidence_save.find_by_name(entry.name)
        others.append((entry.name, bool(twins) and any(
            ET.tostring(t.element) == ET.tostring(entry.element) for t in twins)))
    meta_exp = {k: (t, v) for k, t, v in exp_entry.metadata()}
    meta_ev = {k: (t, v) for k, t, v in ev_entry.metadata()}
    meta_diff = {k: (meta_exp.get(k), meta_ev.get(k))
                 for k in sorted(set(meta_exp) | set(meta_ev)) if meta_exp.get(k) != meta_ev.get(k)}
    return {
        "comparisons": comparisons,
        "extra": extra,
        "others": others,
        "metadata_diff": meta_diff,
        "editor_data_same": exp_entry.content().editor_data == ev_entry.content().editor_data,
        "editor_diff": diff_editor_data(exp_entry.content().editor_data, ev_entry.content().editor_data),
        "order_same": [c.found.index for c in comparisons if c.found is not None]
                      == sorted(c.found.index for c in comparisons if c.found is not None),
        "order": describe_order(comparisons),
        "possible": possible_matches(comparisons, extra),
    }


# --------------------------------------------------------------------------
# Informes
# --------------------------------------------------------------------------

def _status(key: str) -> str:
    info = KEYS.get(key)
    if info is None:
        return "desconocido"
    return "observado" if info.status == OBSERVED else "hipótesis"


def _meaning(key: str) -> str:
    info = KEYS.get(key)
    return info.meaning if info else "—"


def build_report(build: BuildResult, input_path: Path, checks: Sequence[Check], commit: str = "") -> str:
    ok = all(c.ok for c in checks)
    lines = [
        "# Informe de validación · prueba de importación de varios objetos", "",
        f"- Fecha: {datetime.datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- Código: commit `{commit}`" if commit else "- Código: (sin commit)",
        f"- Entrada (copia de trabajo): `{input_path}`",
        f"  - SHA-256: `{build.ws.original_sha256}`",
        f"- Salida: `{build.output}`",
        f"  - SHA-256: `{build.output_sha256}`",
        f"- Nivel de prueba: `{build.target_slot}` «{build.ws.save.level(build.target_slot).name}»",
        f"- Origen de los objetos: «{build.source_name}» (objetos creados con GD; se copian tal cual)",
        f"- Objetos importados: {len(build.expected)}",
        "",
        "## Comprobaciones automáticas", "", "| Resultado | Comprobación |", "|---|---|",
        *[f"| {'OK' if c.ok else 'FALLO'} | {c.text} |" for c in checks],
        "",
        f"**Resultado: {'VÁLIDO' if ok else 'NO VÁLIDO'}** ({sum(c.ok for c in checks)}/{len(checks)})",
        "",
        "## Objetos importados (en este orden)", "",
        "| # | Propiedad a comprobar | ID | Objeto n.º en origen | X, Y en origen | X, Y nuevos | Claves |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, (pick, exp) in enumerate(zip(build.picks, build.expected), start=1):
        lines.append(
            f"| {i} | {pick.feature.name if pick.feature else '—'} | {pick.obj.object_id} | "
            f"{'—' if pick.feature and pick.feature.name == CONTROL_LABEL else pick.obj.index} | "
            f"{pick.obj.get('2')}, {pick.obj.get('3')} | {exp.get('2')}, {exp.get('3')} | {len(exp.pairs)} |"
        )
    if build.missing:
        lines += ["", "Propiedades sin objeto de muestra en el origen: " + ", ".join(build.missing)]

    lines += ["", "## Texto exacto de cada objeto importado", ""]
    for i, exp in enumerate(build.expected, start=1):
        lines.append(f"{i}. `{exp.serialize()}`")

    used_keys = sorted({k for e in build.expected for k in e.keys()}, key=lambda k: (len(k), k))
    lines += ["", "## Claves presentes y nivel de evidencia", "",
              "| Clave | Significado | Estado |", "|---|---|---|"]
    lines += [f"| {k} | {_meaning(k)} | {_status(k)} |" for k in used_keys]
    lines += [
        "", "Solo se modifican las claves 2 y 3 (posición). El resto se copia byte a byte desde",
        "objetos escritos por el propio GD, por lo que sus valores son válidos aunque su",
        "significado no esté verificado.",
        "", "## Limitaciones conocidas", "",
        "- Los colores (21/22) remiten a canales definidos en los ajustes del nivel de origen,",
        "  que no se copian: en el nivel de prueba pueden verse con otros colores. El número de",
        "  canal sí debe conservarse (se ve en «Edit Object»).",
        "- La clave k48 del nivel (posible número de objetos) no se actualiza: es una hipótesis",
        "  sin confirmar (en guardados reales no siempre coincide con el número de objetos).",
        "- Que GD cargue el archivo y conserve las propiedades solo se confirma en el juego y",
        "  comparando con el archivo que GD escribe al guardar el nivel (orden «compare»).",
    ]
    return "\n".join(lines) + "\n"


def evidence_report(data: dict, expected_path: Path, evidence_path: Path) -> str:
    comps = data["comparisons"]
    found = [c for c in comps if c.found is not None]
    lines = [
        "# Comparación con el archivo escrito por GD", "",
        f"- Esperado: `{expected_path}` (SHA-256 `{sha256_file(expected_path)}`)",
        f"- Evidencia: `{evidence_path}` (SHA-256 `{sha256_file(evidence_path)}`)",
        f"- Objetos encontrados: {len(found)}/{len(comps)} · objetos de más en la evidencia: {len(data['extra'])}",
        f"- Mismo orden de objetos: {'sí' if data['order_same'] else 'no'}"
        + ("" if data["order"]["same"] else
           f" · {data['order']['moved']} objetos cambian de posición · "
           + ("coincide con el orden por secciones de 100 de X que se observa en GD 2.1"
              if data["order"]["sections"] else "**no** se explica por secciones de 100 de X")),
        f"- Datos del editor iguales: {'sí' if data['editor_data_same'] else 'no (ver detalle abajo)'}",
        f"- Objetos equivalentes (iguales salvo números reescritos, p. ej. 105→105.0): "
        f"{sum(c.equivalent for c in comps)}/{len(comps)}",
        "", "| # | ID | Encontrado | Texto idéntico | Propiedades iguales | Diferencias |", "|---|---|---|---|---|---|",
    ]
    for c in comps:
        diffs = [f"+{k}={v}" for k, v in c.added.items()]
        diffs += [f"-{k}={v}" for k, v in c.removed.items()]
        diffs += [f"{k}: {a}→{b}" + (" (solo formato numérico)" if _numeric_equal(a, b) else "")
                  for k, (a, b) in c.changed.items()]
        if c.found is not None and not c.order_same:
            diffs.append("orden de claves distinto")
        lines.append(
            f"| {c.position + 1} | {c.expected.object_id} | {'sí' if c.found else 'NO'} | "
            f"{'sí' if c.identical_text else 'no'} | {'sí' if c.same_properties else 'no'} | "
            f"{', '.join(diffs) or '—'} |"
        )
    if data.get("possible"):
        lines += ["", "## Posibles correspondencias (mismo ID, posición distinta; NO cuentan como encontrados)", ""]
        lines += [f"- #{pos + 1} ↔ `{obj.serialize()}`" for pos, obj in data["possible"]]
    diff = data.get("editor_diff") or {}
    if not data["editor_data_same"] and diff:
        lines += ["", "## Datos del editor que cambió GD", ""]
        for k, v in diff["added"].items():
            lines.append(f"- añadida `{k}` = `{v}`")
        for k, v in diff["removed"].items():
            lines.append(f"- quitada `{k}` = `{v}`")
        for k, (a, b) in diff["changed"].items():
            lines.append(f"- `{k}`: `{a}` → `{b}`")
        ch = diff.get("channels") or {}
        for k, v in ch.get("added", {}).items():
            lines.append(f"- kS38: entrada nueva con 6={k} (canal, hipótesis): `{v}`")
        for k, v in ch.get("removed", {}).items():
            lines.append(f"- kS38: entrada quitada con 6={k}: `{v}`")
        for k, (a, b) in ch.get("changed", {}).items():
            lines.append(f"- kS38: entrada 6={k}: `{a}` → `{b}`")
    lines += ["", "## Otros niveles", ""]
    lines += [f"- «{name}»: {'idéntico' if same else 'DISTINTO'}" for name, same in data["others"]]
    if data["metadata_diff"]:
        lines += ["", "## Metadatos del nivel de prueba que cambió GD", ""]
        lines += [f"- {k}: {a} → {b}" for k, (a, b) in data["metadata_diff"].items()]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Línea de comandos
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba de importación de varios objetos")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--input", type=Path, required=True, help="COPIA del guardado")
    b.add_argument("--target-level", required=True)
    b.add_argument("--source-level", required=True)
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--report", type=Path, required=True)
    b.add_argument("--commit", default="")
    c = sub.add_parser("compare")
    c.add_argument("--expected", type=Path, required=True)
    c.add_argument("--evidence", type=Path, required=True)
    c.add_argument("--target-level", required=True)
    c.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        if args.command == "build":
            if args.output.exists():
                raise ValueError(f"{args.output} ya existe: no se sobrescribe")
            input_bytes = args.input.read_bytes()
            build = build_sample_import(args.input, args.target_level, args.source_level, args.output)
            checks = verify_build(input_bytes, args.output.read_bytes(), build.target_slot, build.expected)
            if sha256_bytes(args.input.read_bytes()) != sha256_bytes(input_bytes):
                checks.append(Check(False, "¡la entrada ha cambiado!"))
            else:
                checks.append(Check(True, "la entrada no ha cambiado (SHA-256)"))
            report = build_report(build, args.input, checks, args.commit)
            args.report.write_text(report, encoding="utf-8")
            Path(str(args.output) + ".sha256").write_text(
                f"{build.output_sha256}  {args.output.name}\n", encoding="utf-8")
            print(report)
            return 0 if all(ch.ok for ch in checks) else 1
        data = compare_evidence(args.expected, args.evidence, args.target_level)
        report = evidence_report(data, args.expected, args.evidence)
        args.report.write_text(report, encoding="utf-8")
        print(report)
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
