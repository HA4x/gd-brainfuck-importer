"""Análisis de triggers (solo lectura). Datos sintéticos."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import trigger_survey
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.safe_io import sha256_file
from gd_brainfuck_importer.trigger_survey import analyse_level
from tests.support import write_synthetic_save

LEVEL = [
    "1,1,2,15,3,15,57,2.4",
    "1,901,2,45,3,15,51,2,71,4",     # Move → grupos existentes
    "1,1049,2,75,3,15,51,7",         # Toggle → grupo que no existe
    "1,1268,2,105,3,15,51,0",        # valor 0
    "1,1817,2,135,3,15,80,3",
    "1,1611,2,165,3,15,51,2,80,3",
]


class TestTriggerSurvey(unittest.TestCase):

    def test_analyse_level(self):
        lv = analyse_level("L", [LevelObject.parse(r, i) for i, r in enumerate(LEVEL)])
        self.assertEqual(lv.refs[("901", "51")].existing, 1)
        self.assertEqual(lv.refs[("901", "71")].ratio, 1.0)
        self.assertEqual(lv.refs[("1049", "51")].missing_values[7], 1)
        self.assertEqual(lv.refs[("1268", "51")].zero, 1)
        self.assertIsNone(lv.refs[("1268", "51")].ratio)
        # Grupos 2 y 4 existen en el rango 1..7 → 2/7 por azar.
        self.assertAlmostEqual(lv.baseline, 2 / 7)
        self.assertEqual(lv.items["1817"]["3"], 1)
        self.assertEqual(lv.triggers["1611"], 1)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save = write_synthetic_save(tmp / "s.dat", {"L": LevelContent("kS38,1_0", ";".join(LEVEL) + ";")})
            digest = sha256_file(save)
            for extra in ([], ["--summary"]):
                report = tmp / "r.md"
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(trigger_survey.main([str(save), "--report", str(report), *extra]), 0)
                text = report.read_text(encoding="utf-8")
                self.assertIn("Move (901)", text)
                self.assertEqual("## Nivel «L»" in text, not extra)
            self.assertEqual(sha256_file(save), digest)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(trigger_survey.main([str(save), "--report", str(save)]), 1)


if __name__ == "__main__":
    unittest.main()
