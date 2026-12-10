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
