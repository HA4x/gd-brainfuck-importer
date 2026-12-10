import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import dat_cli
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.safe_io import list_backups, sha256_file
from gd_brainfuck_importer.save_file import SaveFile
from tests.support import write_synthetic_save

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_JSON = ROOT / "examples" / "gd-brainfuck-triggers.json"

DEST = LevelContent("kS38,1_40", "", has_separator=True)
SRC = LevelContent("kS38,1_0", "1,1268,2,15,3,15,51,7;1,1,2,45,3,15,57,7;1,1,2,75,3,15;")


class TestDatCli(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.target = write_synthetic_save(self.tmp / "CCLocalLevels.dat", {"DESTINO": DEST})
        self.source = write_synthetic_save(self.tmp / "origen.dat", {"FUENTE": SRC, "DESTINO": SRC})
        self.digest = sha256_file(self.target)

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = dat_cli.main([str(a) for a in argv])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue()

    def test_info_and_level(self):
        code, out = self.run_cli("info", self.source)
        self.assertEqual(code, 0)
        self.assertIn("formato nativo de GD", out)
        self.assertIn("objetos=3", out)
        code, out = self.run_cli("level", self.source, "--slot", "k_0")
        self.assertIn("Spawn (1268)", out)

    def test_import_objects_with_dependencies(self):
        output = self.tmp / "out.dat"
        code, out = self.run_cli(
            "import-objects", "--target", self.target, "--target-slot", "k_0",
            "--source", self.source, "--source-slot", "k_0",
            "--select", "triggers", "--output", output,
        )
        self.assertEqual(code, 0, out)
        self.assertIn("Añadidos por dependencias: 1", out)
        objects = SaveFile.load(output).level("k_0").content().objects
        self.assertEqual(objects, ["1,1268,2,15,3,15,51,7", "1,1,2,45,3,15,57,7"])
        self.assertEqual(sha256_file(self.target), self.digest)

    def test_links_and_items_against_target(self):
        target = write_synthetic_save(self.tmp / "t.dat", {
            "DESTINO": LevelContent("kS38,1_0", "1,1,2,15,3,15,108,3;1,1817,2,45,3,15,36,1,80,2,77,1;")})
        source = write_synthetic_save(self.tmp / "s.dat", {
            "FUENTE": LevelContent("kS38,1_0", "1,1,2,15,3,15,108,3;1,1817,2,45,3,15,36,1,80,2,77,5;")})
        for extra, link in (([], "1"), (["--no-remap-links"], "3")):
            output = self.tmp / f"links{len(extra)}.dat"
            code, out = self.run_cli(
                "import-objects", "--target", target, "--target-slot", "k_0",
                "--source", source, "--source-slot", "k_0", "--select", "all",
                "--position", "offset", "--x", "300", "--output", output, *extra,
            )
            self.assertEqual(code, 0, out)
            self.assertIn("Item IDs (80) que ya usa el destino: 2", out)
            objects = SaveFile.load(output).level("k_0").content().objects
            self.assertEqual(objects[2], f"1,1,2,315,3,15,108,{link}")
            self.assertTrue(objects[3].endswith("80,2,77,5"))  # 80 no se toca

    def test_dry_run_writes_nothing(self):
        code, out = self.run_cli(
            "import-objects", "--target", self.target, "--target-slot", "k_0",
            "--source", self.source, "--source-slot", "k_0", "--dry-run",
        )
        self.assertEqual(code, 0)
        self.assertIn("Simulación", out)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["CCLocalLevels.dat", "origen.dat"])

    def test_output_required_and_never_the_target(self):
        code, _ = self.run_cli("import-levels", "--target", self.target, "--source", self.source)
        self.assertNotEqual(code, 0)
        code, out = self.run_cli("import-levels", "--target", self.target,
                                 "--source", self.source, "--output", self.target)
        self.assertEqual(code, 1)
        self.assertEqual(sha256_file(self.target), self.digest)

    def test_import_levels_copy(self):
        output = self.tmp / "out.dat"
        code, out = self.run_cli("import-levels", "--target", self.target, "--source", self.source,
                                 "--on-duplicate", "copia", "--output", output)
        self.assertEqual(code, 0, out)
        self.assertIn("Duplicado: «DESTINO»", out)
        self.assertEqual(SaveFile.load(output).names(), ["FUENTE", "DESTINO (2)", "DESTINO"])

    def test_import_bf(self):
        output = self.tmp / "bf.dat"
        code, out = self.run_cli("import-bf", "--target", self.target, "--target-slot", "k_0",
                                 "--json", EXAMPLE_JSON, "--output", output)
        self.assertEqual(code, 0, out)
        self.assertIn("verificado jugando en GD 2.2", out)
        self.assertIn("salida(s) de bucle", out)
        written = SaveFile.load(output).level("k_0").content().objects
        # Spawn de entrada + 51 triggers + 3 salidas diferidas + contador y etiqueta de a, b, c.
        self.assertEqual(len(written), 61)
        self.assertIn("3 contador(es)", out)
        bare = self.tmp / "bf-sin.dat"
        code, out = self.run_cli("import-bf", "--target", self.target, "--target-slot", "k_0",
                                 "--json", EXAMPLE_JSON, "--no-counters", "--output", bare)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(SaveFile.load(bare).level("k_0").content().objects), 55)

    def test_check(self):
        code, out = self.run_cli("check", self.target)
        self.assertEqual(code, 0)
        bad = self.tmp / "malo.dat"
        bad.write_bytes(b"\x00\x01")
        code, out = self.run_cli("check", bad)
        self.assertEqual(code, 1)
        self.assertIn("Error", out)

    def test_backup_restore_and_replace(self):
        backups = self.tmp / "backups"
        code, _ = self.run_cli("backup", self.target, "--dir", backups)
        self.assertEqual(code, 0)
        backup = list_backups(backups)[0]

        output = self.tmp / "out.dat"
        self.run_cli("import-levels", "--target", self.target, "--source", self.source,
                     "--slots", "k_0", "--output", output)
        code, out = self.run_cli("replace-original", "--copy", output, "--original", self.target,
                                 "--expected-sha", self.digest, "--dir", backups)
        self.assertEqual(code, 1)  # falta --confirm
        self.assertEqual(sha256_file(self.target), self.digest)

        code, out = self.run_cli("replace-original", "--copy", output, "--original", self.target,
                                 "--expected-sha", self.digest, "--confirm", "--dir", backups)
        self.assertEqual(code, 0, out)
        self.assertEqual(SaveFile.load(self.target).names(), ["FUENTE", "DESTINO"])

        code, out = self.run_cli("restore", backup.path, "--to", self.target, "--dir", backups)
        self.assertEqual(code, 0, out)
        self.assertEqual(sha256_file(self.target), self.digest)


if __name__ == "__main__":
    unittest.main()
