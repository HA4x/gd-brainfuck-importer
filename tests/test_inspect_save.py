
import contextlib
import importlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import inspect_save
from tests.support import (
    REAL_LEVEL_FIXTURE,
    REAL_LEVEL_NAME,
    load_real_level_content,
    write_synthetic_save,
)


class TestInspectSave(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

        self.content = load_real_level_content()
        self.save_path = write_synthetic_save(
            self.tmp / "CCLocalLevels.dat",
            {REAL_LEVEL_NAME: self.content},
        )

    def test_import_has_no_side_effects(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            importlib.reload(inspect_save)
        self.assertEqual(stdout.getvalue(), "")

    def test_inspect_level(self):
        inspection = inspect_save.inspect_level(self.save_path, REAL_LEVEL_NAME)

        self.assertEqual(inspection.content, self.content)
        self.assertEqual(
            inspection.decoded_text,
            REAL_LEVEL_FIXTURE.read_text(encoding="utf-8"),
        )
        self.assertGreater(inspection.k4_size, 0)

    def test_inspect_unknown_level(self):
        with self.assertRaises(ValueError):
            inspect_save.inspect_level(self.save_path, "NO EXISTE")

    def test_main_writes_decoded_copy(self):
        output = self.tmp / "out" / "decoded.txt"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = inspect_save.main([
                "--save", str(self.save_path),
                "--level", REAL_LEVEL_NAME,
                "--output", str(output),
            ])

        self.assertEqual(code, 0)
        self.assertEqual(
            output.read_text(encoding="utf-8"),
            REAL_LEVEL_FIXTURE.read_text(encoding="utf-8"),
        )
        self.assertIn("Objetos existentes: 8", stdout.getvalue())

    def test_main_missing_save(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = inspect_save.main([
                "--save", str(self.tmp / "no-existe.dat"),
                "--output", str(self.tmp / "x.txt"),
            ])

        self.assertEqual(code, 1)
        self.assertFalse((self.tmp / "x.txt").exists())


if __name__ == "__main__":
    unittest.main()
