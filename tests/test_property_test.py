"""Prueba controlada de claves: construcción y verificación (datos sintéticos)."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import property_test
from gd_brainfuck_importer.import_check import verify_build
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.property_test import ROWS, build_property_test, layout
from gd_brainfuck_importer.safe_io import sha256_file
from gd_brainfuck_importer.save_file import SaveFile
from tests.support import write_synthetic_save


class TestPropertyTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.input = write_synthetic_save(self.tmp / "in.dat", {
            "PRUEBA": LevelContent("kS38,1_40", "", has_separator=True),
            "OTRO": LevelContent("kS38,1_1", "1,1,2,15,3,15;"),
        })

    def test_cases_are_controlled(self):
        cases = [c for row in ROWS for c in row]
        self.assertEqual([c.number for c in cases], list(range(1, len(cases) + 1)))
        for row in ROWS:
            # Cada fila tiene al menos un control sin claves extra.
            self.assertTrue(any(not c.extra for c in row))
        for case in cases:
            # Nunca claves de referencia a otros objetos ni triggers.
            self.assertFalse({k for k, _ in case.extra} & {"51", "71", "80", "36"})
        positions = [(x, y) for _, x, y in layout()]
        self.assertEqual(len(positions), len(set(positions)))

    def test_build_and_verify(self):
        digest = sha256_file(self.input)
        build = build_property_test(self.input, "PRUEBA", self.tmp / "out.dat")
        self.assertEqual(sha256_file(self.input), digest)
        written = SaveFile.load(self.tmp / "out.dat").level("k_0").content().objects
        self.assertEqual(written, [o.serialize() for o in build.expected])
        self.assertEqual(written[0], "1,8,2,165,3,105")
        self.assertEqual(written[1], "1,914,2,165,3,150,31,MQ==")
        self.assertIn("1,8,2,285,3,105,6,90", written)
        checks = verify_build(self.input.read_bytes(), (self.tmp / "out.dat").read_bytes(),
                              build.target_slot, build.expected)
        self.assertTrue(all(c.ok for c in checks), [c.text for c in checks if not c.ok])

    def test_cli_refuses_overwrite_and_non_empty_level(self):
        out, report = self.tmp / "o.dat", self.tmp / "r.md"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(property_test.main(["build", "--input", str(self.input), "--target-level", "PRUEBA",
                                                 "--output", str(out), "--report", str(report)]), 0)
            self.assertEqual(property_test.main(["build", "--input", str(self.input), "--target-level", "PRUEBA",
                                                 "--output", str(out), "--report", str(report)]), 1)
            self.assertEqual(property_test.main(["build", "--input", str(self.input), "--target-level", "OTRO",
                                                 "--output", str(self.tmp / "x.dat"), "--report", str(report)]), 1)
        self.assertIn("VÁLIDO", report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
