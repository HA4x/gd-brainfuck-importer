"""Inventario de claves (solo lectura). Datos sintéticos."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import key_survey
from gd_brainfuck_importer.key_survey import survey_saves, value_kind
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.safe_io import sha256_file
from tests.support import write_synthetic_save


class TestKeySurvey(unittest.TestCase):

    def test_value_kind(self):
        self.assertEqual(value_kind("12"), "entero")
        self.assertEqual(value_kind("-7.5"), "decimal")
        self.assertEqual(value_kind("0a1a0.5a0a0"), "cadena con 'a'")
        self.assertEqual(value_kind("10.31.4"), "lista con '.'")
        self.assertEqual(value_kind("cg=="), "texto")
        self.assertEqual(value_kind(""), "vacío")

    def test_survey_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save = write_synthetic_save(tmp / "s.dat", {
                "A": LevelContent("kS38,1_0", "1,901,2,15,3,15,51,3,28,30;1,1,2,45,3,15,57,3;"),
                "B": LevelContent("kS38,1_0", "1,1,2,15,3,15,6,90;"),
            })
            survey = survey_saves([save], detail_ids=["901"])
            self.assertEqual((survey.levels, survey.objects), (2, 3))
            self.assertEqual(survey.keys["1"].count, 3)
            self.assertEqual(survey.keys["28"].object_ids["901"], 1)
            self.assertEqual(survey.detail_values[("901", "51")]["3"], 1)
            self.assertEqual(survey_saves([save], level="B").objects, 1)

            digest = sha256_file(save)
            report = tmp / "r.md"
            with contextlib.redirect_stdout(io.StringIO()):
                code = key_survey.main([str(save), "--objects", "901", "--report", str(report)])
            self.assertEqual(code, 0)
            self.assertEqual(sha256_file(save), digest)
            text = report.read_text(encoding="utf-8")
            self.assertIn("| 51 |", text)
            self.assertIn("Move (901)", text)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(key_survey.main([str(save), "--report", str(save)]), 1)


if __name__ == "__main__":
    unittest.main()
