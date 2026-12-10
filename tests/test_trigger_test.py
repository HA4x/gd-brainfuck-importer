"""Prueba mínima de triggers: construcción (datos sintéticos)."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import trigger_test
from gd_brainfuck_importer.gd_keys import is_trigger
from gd_brainfuck_importer.group_refs import groups_defined, references_of
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.save_file import SaveFile
from tests.support import write_synthetic_save


class TestTriggerTest(unittest.TestCase):

    def test_cases_are_consistent(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects())]
        members = groups_defined(objects)
        for obj in objects:
            if is_trigger(obj.object_id):
                # Forma de GD 2.1: todos los triggers llevan 36,1.
                self.assertEqual(obj.get("36"), "1", obj.serialize())
                for ref in references_of(obj)[0]:
                    self.assertIn(ref.group, members, obj.serialize())
        # Cada grupo objetivo tiene un único dueño: los casos no se mezclan.
        self.assertTrue(all(len(v) == 1 for v in members.values()))
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))

    def test_inject6_keeps_inject5_trigger_keys_and_is_visible(self):
        def triggers(cases):
            out = []
            for case in cases:
                for raw in case.objects:
                    obj = LevelObject.parse(raw)
                    if is_trigger(obj.object_id):
                        out.append([(k, v) for k, v in obj.pairs if k not in ("2", "3")])
            return out
        self.assertEqual(triggers(trigger_test.CASES), triggers(trigger_test.CASES_V2))
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(trigger_test.CASES_V2))]
        members = groups_defined(objects)
        for case in trigger_test.CASES_V2:
            parsed = [LevelObject.parse(r) for r in case.objects]
            blocks = [o for o in parsed if o.object_id == "1"]
            labels = [o for o in parsed if o.object_id == "914"]
            self.assertEqual(len(blocks), 1)
            self.assertGreaterEqual(float(labels[0].y) - float(blocks[0].y), 60)
            # El trigger que se activa al pasar está a 150–200 unidades del bloque.
            starters = [o for o in parsed if is_trigger(o.object_id) and o.get("62") is None]
            for t in starters:
                self.assertLessEqual(float(blocks[0].x) - float(t.x), 200, case.name)
        for obj in objects:
            for ref in references_of(obj)[0]:
                self.assertIn(ref.group, members)

    def test_suite_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save = write_synthetic_save(tmp / "in.dat", {"PRUEBA": LevelContent("kS38,1_40", "", has_separator=True)})
            with contextlib.redirect_stdout(io.StringIO()):
                code = trigger_test.main(["build", "--input", str(save), "--target-level", "PRUEBA", "--suite", "inject6",
                                          "--output", str(tmp / "o.dat"), "--report", str(tmp / "r.md")])
            self.assertEqual(code, 0)
            written = SaveFile.load(tmp / "o.dat").level("k_0").content().objects
            self.assertEqual(written, trigger_test.all_objects(trigger_test.CASES_V2))
            self.assertIn("(inject6)", (tmp / "r.md").read_text(encoding="utf-8"))

    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save = write_synthetic_save(tmp / "in.dat", {
                "PRUEBA": LevelContent("kS38,1_40", "", has_separator=True),
                "OTRO": LevelContent("kS38,1_1", "1,1,2,15,3,15;"),
            })
            out, rep = tmp / "o.dat", tmp / "r.md"
            with contextlib.redirect_stdout(io.StringIO()):
                code = trigger_test.main(["build", "--input", str(save), "--target-level", "PRUEBA",
                                          "--output", str(out), "--report", str(rep)])
            self.assertEqual(code, 0)
            written = SaveFile.load(out).level("k_0").content().objects
            self.assertEqual(written, trigger_test.all_objects())
            self.assertIn("VÁLIDO", rep.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
