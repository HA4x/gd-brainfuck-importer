"""Objetos, referencias de grupo, dependencias, remapeo e importación.

Los objetos de prueba son sintéticos. Las claves de grupo (57/51/71) siguen
la hipótesis documentada en gd_keys; los tests comprueban la lógica, no
confirman el significado de esas claves en el juego.
"""

import unittest

from gd_brainfuck_importer.group_refs import (
    apply_remap,
    default_max_group,
    find_conflicts,
    plan_remap,
    references_of,
    resolve_dependencies,
)
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_objects import (
    LevelObject,
    bounding_box,
    format_number,
    offset_objects,
    parse_objects,
)
from gd_brainfuck_importer.object_importer import (
    POSITION_AFTER_LAST,
    POSITION_AT,
    POSITION_OFFSET,
    ImportOptions,
    apply_plan,
    build_plan,
    select_all,
    select_by_group,
    select_triggers,
)
from gd_brainfuck_importer.save_file import SaveFile
from gd_brainfuck_importer.save_format import encode_save_bytes
from tests.support import build_save_xml

# Origen: un Spawn (grupo 5) que activa el grupo 7, que contiene un Move que
# mueve el grupo 9 (dos bloques). Un bloque suelto y un Toggle externo que
# apunta al grupo 9 (dependencia entrante).
SOURCE = [
    "1,1268,2,15,3,15,51,7",                 # 0 Spawn → 7
    "1,901,2,45,3,15,57,7,51,9,71,3",        # 1 Move (grupo 7) → 9, segundo 3
    "1,1,2,75,3,15,57,9,6,90,32,1.5",        # 2 bloque grupo 9, rotado/escalado
    "1,1,2,105,3,15,57,9.12",                # 3 bloque grupos 9 y 12
    "1,1,2,135,3,45",                        # 4 bloque suelto
    "1,1049,2,165,3,15,51,9",                # 5 Toggle → 9
    "1,1006,2,195,3,15,51,4",                # 6 Pulse a canal: sin 52 (51 no es grupo)
    "1,9999,2,225,3,15,51,7",                # 7 objeto desconocido con 51
]
TARGET = [
    "1,1,2,15,3,15,57,9",                    # el destino ya usa el grupo 9
    "1,1268,2,600,3,15,51,1",
]


def objs(raws):
    return [LevelObject.parse(r, i) for i, r in enumerate(raws)]


class TestLevelObject(unittest.TestCase):

    def test_unmodified_object_is_identical(self):
        raw = "1,1,2,75.50,3,15,57,9,6,90,32,1.5,155,1"
        obj = LevelObject.parse(raw)
        self.assertEqual(obj.serialize(), raw)
        self.assertEqual(obj.copy().serialize(), raw)

    def test_set_keeps_order_and_other_values(self):
        obj = LevelObject.parse("1,1,2,75,3,15,6,90")
        obj.set("2", "105")
        obj.set("57", "4")
        self.assertEqual(obj.serialize(), "1,1,2,105,3,15,6,90,57,4")

    def test_leftover_is_preserved(self):
        obj = LevelObject.parse("1,1,2,3,9")
        obj.set("2", "4")
        self.assertEqual(obj.serialize(), "1,1,2,4,9")

    def test_groups(self):
        self.assertEqual(LevelObject.parse("1,1,57,9.12").groups, [9, 12])
        self.assertEqual(LevelObject.parse("1,1").groups, [])

    def test_offset_preserves_rotation_scale(self):
        moved = offset_objects(objs(SOURCE[2:3]), dx=30, dy=-15)[0]
        self.assertEqual(moved.serialize(), "1,1,2,105,3,0,57,9,6,90,32,1.5")
        self.assertEqual(SOURCE[2], objs(SOURCE[2:3])[0].serialize())

    def test_format_number(self):
        self.assertEqual(format_number(165.0), "165")
        self.assertEqual(format_number(10.25), "10.25")
        self.assertEqual(format_number(-0.0), "0")

    def test_parse_objects_and_box(self):
        items = parse_objects(LevelContent("kS38,x", ";".join(SOURCE) + ";"))
        self.assertEqual(len(items), 8)
        self.assertEqual(bounding_box(items), (15, 15, 225, 45))


class TestReferences(unittest.TestCase):

    def test_references_and_unknown(self):
        source = objs(SOURCE)
        refs, unknown = references_of(source[1])
        self.assertEqual([(r.key, r.group) for r in refs], [("51", 9), ("71", 3)])
        self.assertEqual(unknown, [])

        refs, unknown = references_of(source[6])
        self.assertEqual(refs, [])
        self.assertIn("canal", unknown[0].reason)

        refs, unknown = references_of(source[7])
        self.assertEqual(refs, [])
        self.assertIn("desconocido", unknown[0].reason)

    def test_pulse_group_only_with_52(self):
        # Formato observado en GD 2.1/2.2 (reports/fase4-triggers-gd21.md).
        refs, unknown = references_of(LevelObject.parse("1,1006,2,15,3,15,51,12,52,1"))
        self.assertEqual([(r.key, r.group) for r in refs], [("51", 12)])
        self.assertEqual(unknown, [])
        for raw in ("1,1006,2,15,3,15,51,1000", "1,1006,2,15,3,15,51,12,52,0"):
            refs, unknown = references_of(LevelObject.parse(raw))
            self.assertEqual(refs, [])
            self.assertIn("canal", unknown[0].reason)

    def test_pulse_to_channel_does_not_pull_group_objects(self):
        source = objs(["1,1006,2,15,3,15,51,9", "1,1,2,45,3,15,57,9"])
        report = resolve_dependencies(source, [0])
        self.assertEqual(report.added, [])
        self.assertEqual(report.missing_groups, {})

    def test_dependencies_are_included(self):
        report = resolve_dependencies(objs(SOURCE), [0])
        # Spawn → grupo 7 (Move) → grupo 9 (bloques 2 y 3).
        self.assertEqual(report.final, [0, 1, 2, 3])
        self.assertEqual(report.added, [1, 2, 3])
        self.assertEqual(report.missing_groups, {3: [1]})
        # El Toggle (5) apunta a 9 y no se importa: dependencia entrante.
        self.assertEqual(report.incoming, {9: [5]})

    def test_dependencies_only_reported(self):
        report = resolve_dependencies(objs(SOURCE), [0], include_dependencies=False)
        self.assertEqual(report.final, [0])
        self.assertEqual(report.not_included, {7: [0]})
        self.assertTrue(any("no se importan" in w for w in report.warnings()))

    def test_conflicts_and_remap(self):
        source = objs(SOURCE)
        chosen = [source[i] for i in (0, 1, 2, 3)]
        target = objs(TARGET)
        conflicts = find_conflicts(chosen, target)
        self.assertEqual(conflicts, {9})

        mapping = plan_remap(conflicts, reserved={1, 2, 3, 7, 9, 12})
        self.assertEqual(mapping, {9: 4})

        remapped = apply_remap(chosen, mapping)
        self.assertEqual(remapped[1].get("51"), "4")
        self.assertEqual(remapped[1].get("71"), "3")
        self.assertEqual(remapped[2].get("57"), "4")
        self.assertEqual(remapped[3].get("57"), "4.12")
        self.assertEqual(remapped[0].serialize(), SOURCE[0])
        # Los originales no cambian.
        self.assertEqual(chosen[1].get("51"), "9")

    def test_remap_limit(self):
        with self.assertRaises(ValueError):
            plan_remap({5}, reserved=set(range(1, 1000)), max_group=999)
        self.assertEqual(default_max_group("34"), 999)
        self.assertEqual(default_max_group("51"), 9999)
        self.assertEqual(default_max_group(None), 9999)

    def test_selection_helpers(self):
        source = objs(SOURCE)
        self.assertEqual(select_all(source), list(range(8)))
        self.assertEqual(select_triggers(source), [0, 1, 5, 6])
        self.assertEqual(select_by_group(source, 9), [2, 3])


class TestImportPlan(unittest.TestCase):

    def test_plan_without_remap_warns_conflict(self):
        plan = build_plan(objs(SOURCE), [0], objs(TARGET))
        self.assertEqual(plan.count, 4)
        self.assertEqual(plan.trigger_count, 2)
        self.assertEqual(plan.remap, {})
        self.assertTrue(any("conflicto" in w for w in plan.warnings))
        # Sin remapeo ni desplazamiento: texto idéntico.
        self.assertEqual([o.serialize() for o in plan.objects_to_add], SOURCE[:4])

    def test_plan_with_remap_and_position(self):
        options = ImportOptions(remap_groups=True, position_mode=POSITION_AT, x=300, y=105)
        plan = build_plan(objs(SOURCE), [0], objs(TARGET), options)
        # Reservados: destino {1, 9} + importados {3, 7, 9, 12} → primer libre 2.
        self.assertEqual(plan.remap, {9: 2})
        self.assertEqual((plan.dx, plan.dy), (285, 90))
        first = plan.objects_to_add[0]
        self.assertEqual((first.get("2"), first.get("3")), ("300", "105"))
        self.assertTrue(any("verificado" in w for w in plan.warnings))

    def test_position_modes(self):
        plan = build_plan(objs(SOURCE), [4], objs(TARGET),
                          ImportOptions(position_mode=POSITION_OFFSET, x=10, y=20))
        self.assertEqual(plan.objects_to_add[0].serialize(), "1,1,2,145,3,65")

        plan = build_plan(objs(SOURCE), [4], objs(TARGET),
                          ImportOptions(position_mode=POSITION_AFTER_LAST, margin=90))
        self.assertEqual(plan.objects_to_add[0].get("2"), "690")

    def test_empty_selection(self):
        with self.assertRaises(ValueError):
            build_plan(objs(SOURCE), [], objs(TARGET))

    def test_apply_plan_appends_to_level(self):
        xml = build_save_xml({
            "DESTINO": LevelContent("kS38,1_40", ";".join(TARGET) + ";"),
            "OTRO": LevelContent("kS38,1_0", "1,1,2,15,3,15;"),
        })
        save = SaveFile.from_bytes(encode_save_bytes(xml))
        target = save.level("k_0")
        other_k4 = save.level("k_1").raw_k4

        plan = build_plan(objs(SOURCE), [0], objs(TARGET))
        total = apply_plan(target, plan)

        self.assertEqual(total, 6)
        content = save.level("k_0").content()
        self.assertEqual(content.objects, TARGET + SOURCE[:4])
        self.assertEqual(content.editor_data, "kS38,1_40")
        self.assertEqual(save.level("k_1").raw_k4, other_k4)

        # El plan queda obsoleto si el destino cambia.
        with self.assertRaises(ValueError):
            apply_plan(target, plan)


if __name__ == "__main__":
    unittest.main()
