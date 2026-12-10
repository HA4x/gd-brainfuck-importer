"""Fusión de niveles, copias de seguridad, validación y sesión de trabajo.

Todo usa guardados sintéticos en directorios temporales.
"""

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_merger import (
    ON_DUPLICATE_COPY,
    ON_DUPLICATE_REPLACE,
    ON_DUPLICATE_SKIP,
    find_duplicates,
    import_levels,
    unique_copy_name,
)
from gd_brainfuck_importer.object_importer import ImportOptions
from gd_brainfuck_importer.safe_io import (
    Expectation,
    ValidationError,
    create_backup,
    expectation_for,
    list_backups,
    replace_original,
    restore_backup,
    sha256_file,
    validate_save_file,
    write_save,
)
from gd_brainfuck_importer.save_file import SaveFile
from gd_brainfuck_importer.save_format import encode_save_bytes
from gd_brainfuck_importer.workspace import (
    Workspace,
    brainfuck_objects,
    load_brainfuck_document,
)
from tests.support import write_synthetic_save

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_JSON = ROOT / "examples" / "gd-brainfuck-triggers.json"

A = LevelContent("kS38,1_40", "1,1,2,15,3,15;")
B = LevelContent("kS38,1_0", "1,1268,2,15,3,15,51,7;1,1,2,45,3,15,57,7;")
C = LevelContent("kS38,1_1", "", has_separator=True)


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def save(self, name, levels):
        return write_synthetic_save(self.tmp / name, levels)


class TestLevelMerger(TempDirTest):

    def setUp(self):
        super().setUp()
        self.target = SaveFile.load(self.save("dest.dat", {"A": A, "B": B}))
        self.source = SaveFile.load(self.save("src.dat", {"B": B, "NUEVO": C, "A": C}))

    def test_find_duplicates(self):
        dups = {d.name: d for d in find_duplicates(self.source.levels(), self.target)}
        self.assertEqual(set(dups), {"A", "B"})
        self.assertTrue(dups["B"].same_content)
        self.assertFalse(dups["A"].same_content)

    def test_skip(self):
        result = import_levels(self.source.levels(), self.target, ON_DUPLICATE_SKIP)
        self.assertEqual(result.added, ["NUEVO"])
        self.assertEqual(result.skipped, ["B", "A"])
        self.assertEqual(self.target.names(), ["NUEVO", "A", "B"])

    def test_copy_keeps_all_metadata(self):
        source_entry = self.source.level("k_2")  # "A" vacío
        source_entry.set_text("k3", base64.urlsafe_b64encode(b"desc").decode())
        source_entry.set_text("k5", "Autor")
        result = import_levels([source_entry], self.target, ON_DUPLICATE_COPY)
        self.assertEqual(result.copied, [("A", "A (2)")])
        new = self.target.level("k_0")
        self.assertEqual((new.name, new.author, new.description), ("A (2)", "Autor", "desc"))
        self.assertEqual(new.raw_k4, source_entry.raw_k4)
        self.assertEqual(source_entry.name, "A")  # el origen no cambia

    def test_replace(self):
        import_levels([self.source.level("k_2")], self.target, ON_DUPLICATE_REPLACE)
        self.assertEqual(self.target.names(), ["A", "B"])
        self.assertEqual(self.target.level("k_0").content().objects, [])

    def test_replace_ambiguous_is_atomic(self):
        self.target.add_level(self.target.level("k_0").element)  # dos «A»
        names_before = self.target.names()
        with self.assertRaises(ValueError):
            import_levels(self.source.levels(), self.target, ON_DUPLICATE_REPLACE)
        self.assertEqual(self.target.names(), names_before)

    def test_per_level_policies(self):
        policies = {"k_0": ON_DUPLICATE_COPY, "k_2": ON_DUPLICATE_SKIP}
        result = import_levels(self.source.levels(), self.target, ON_DUPLICATE_SKIP, policies)
        self.assertEqual(result.copied, [("B", "B (2)")])
        self.assertEqual(self.target.names(), ["B (2)", "NUEVO", "A", "B"])

    def test_unique_copy_name(self):
        self.assertEqual(unique_copy_name("X", ["X", "X (2)"]), "X (3)")


class TestBackups(TempDirTest):

    def test_create_list_restore(self):
        original = self.save("CCLocalLevels.dat", {"A": A})
        digest = sha256_file(original)
        backups = self.tmp / "backups"

        info = create_backup(original, backups)
        self.assertEqual(info.sha256, digest)
        self.assertEqual(sha256_file(info.path), digest)
        self.assertEqual(json.loads(info.manifest.read_text())["sha256"], digest)
        self.assertEqual([b.path for b in list_backups(backups)], [info.path])

        # Se estropea el original y se restaura.
        original.write_bytes(b"roto")
        previous = restore_backup(info, original, backups)
        self.assertEqual(sha256_file(original), digest)
        self.assertEqual(previous.path.read_bytes(), b"roto")

    def test_damaged_backup_is_refused(self):
        original = self.save("CCLocalLevels.dat", {"A": A})
        info = create_backup(original, self.tmp / "backups")
        info.path.write_bytes(b"alterado")
        with self.assertRaises(ValidationError):
            restore_backup(info, original, self.tmp / "backups")
        self.assertNotEqual(original.read_bytes(), b"alterado")


class TestWriteAndValidate(TempDirTest):

    def setUp(self):
        super().setUp()
        self.original = self.save("CCLocalLevels.dat", {"A": A, "B": B})
        self.digest = sha256_file(self.original)

    def test_write_valid_copy(self):
        save = SaveFile.load(self.original)
        out = self.tmp / "out" / "nuevo.dat"
        result = write_save(save, out, expectation_for(save, save.snapshot()))
        self.assertEqual(result.sha256, sha256_file(out))
        self.assertEqual(sha256_file(self.original), self.digest)
        self.assertEqual(validate_save_file(out, expectation_for(save)), [])

    def test_refuses_to_overwrite_source(self):
        save = SaveFile.load(self.original)
        with self.assertRaises(ValueError):
            write_save(save, self.original, expectation_for(save))
        alias = self.tmp / "alias.dat"
        try:
            os.symlink(self.original, alias)
        except OSError:
            # Windows sin «Modo de desarrollador» no permite crear enlaces simbólicos.
            self.skipTest("el sistema no permite crear enlaces simbólicos")
        with self.assertRaises(ValueError):
            write_save(save, alias, expectation_for(save))
        self.assertEqual(sha256_file(self.original), self.digest)

    def test_failed_validation_leaves_nothing(self):
        save = SaveFile.load(self.original)
        expected = expectation_for(save)
        save.level("k_0").set_text("k2", "CAMBIADO")  # memoria ≠ expectativa
        out = self.tmp / "out.dat"
        with self.assertRaises(ValidationError):
            write_save(save, out, expected)
        self.assertFalse(out.exists())
        self.assertEqual([p.name for p in self.tmp.iterdir() if p.name.startswith(".tmp")], [])

    def test_validation_detects_lost_level_and_objects(self):
        save = SaveFile.load(self.original)
        out = self.tmp / "out.dat"
        out.write_bytes(save.to_bytes())
        expected = Expectation(
            levels=save.snapshot(),
            object_counts={"k_1": 99},
            must_keep=save.snapshot(),
        )
        errors = validate_save_file(out, expected)
        self.assertTrue(any("99" in e for e in errors))

        lost = SaveFile.load(self.original)
        lost._container.remove(list(lost._container)[-1])
        lost._container.remove(list(lost._container)[-1])
        out.write_bytes(lost.to_bytes())
        errors = validate_save_file(out, Expectation(levels=lost.snapshot(), must_keep=save.snapshot()))
        self.assertTrue(any("«B»" in e for e in errors))

    def test_validation_of_unreadable_file(self):
        out = self.tmp / "basura.dat"
        out.write_bytes(b"no es un guardado")
        self.assertTrue(validate_save_file(out, Expectation(levels=[])))

    def test_replace_original_requires_confirmation_and_same_sha(self):
        save = SaveFile.load(self.original)
        save.level("k_0").set_text("k2", "MODIFICADO")
        copy = self.tmp / "copia.dat"
        write_save(save, copy, expectation_for(save))
        backups = self.tmp / "backups"

        with self.assertRaises(ValueError):
            replace_original(copy, self.original, self.digest, backups, confirmed=False)
        with self.assertRaises(ValidationError):
            replace_original(copy, self.original, "0" * 64, backups, confirmed=True)
        self.assertEqual(sha256_file(self.original), self.digest)

        backup = replace_original(copy, self.original, self.digest, backups, confirmed=True)
        self.assertEqual(sha256_file(self.original), sha256_file(copy))
        self.assertEqual(backup.sha256, self.digest)
        self.assertEqual(SaveFile.load(self.original).names(), ["MODIFICADO", "B"])


class TestWorkspace(TempDirTest):

    def test_full_object_import_flow(self):
        target_path = self.save("CCLocalLevels.dat", {"DESTINO": C, "OTRO": A})
        source_path = self.save("origen.dat", {"FUENTE": B})
        digest = sha256_file(target_path)

        ws = Workspace.open(target_path)
        source = SaveFile.load(source_path)
        from gd_brainfuck_importer.object_importer import level_objects
        src_objects = level_objects(source.level("k_0"))
        plan = ws.plan_objects(src_objects, [0], "k_0", ImportOptions())
        self.assertEqual(plan.count, 2)  # el Spawn y su grupo 7
        ws.apply_objects(plan, "k_0")
        self.assertTrue(ws.modified)

        out = self.tmp / "out" / "CCLocalLevels_mod.dat"
        ws.save_copy(out)
        self.assertEqual(sha256_file(target_path), digest)
        written = SaveFile.load(out)
        self.assertEqual(len(written.level("k_0").content().objects), 2)
        self.assertEqual(written.level("k_1").raw_k4, SaveFile.load(target_path).level("k_1").raw_k4)
        with self.assertRaises(ValueError):
            ws.save_copy(target_path)

    def test_level_import_and_replace_original(self):
        target_path = self.save("CCLocalLevels.dat", {"A": A})
        source_path = self.save("origen.dat", {"A": C, "Z": B})
        ws = Workspace.open(target_path)
        ws.import_levels(SaveFile.load(source_path), ["k_0", "k_1"], ON_DUPLICATE_REPLACE)
        self.assertEqual(ws.save.names(), ["Z", "A"])  # Z nuevo en k_0; A reemplazado en su slot

        out = self.tmp / "nuevo.dat"
        ws.save_copy(out)
        ws.replace_original(out, self.tmp / "backups", confirmed=True)
        self.assertEqual(SaveFile.load(target_path).names(), ["Z", "A"])
        self.assertEqual(len(list_backups(self.tmp / "backups")), 1)
        self.assertTrue(any("sustituido" in line for line in ws.log))

    def test_brainfuck_flow(self):
        target_path = self.save("CCLocalLevels.dat", {"DESTINO": C})
        document = load_brainfuck_document(EXAMPLE_JSON)
        bare = brainfuck_objects(document, counters=False)
        # Spawn de entrada + triggers + una salida diferida por bucle con salida (3).
        self.assertEqual(len(bare), len(document["triggers"]) + 4)
        objects = brainfuck_objects(document)
        counters = [o for o in objects if o.object_id == "1615"]
        self.assertEqual([o.get("80") for o in counters], ["1", "2", "3"])   # a, b, c (sin tmp0)
        last_trigger = max(float(o.x) for o in bare)
        self.assertTrue(all(float(o.x) > last_trigger for o in counters))
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        result = simulate_gd([o.serialize() for o in objects], Assumptions.verified_gd22_loops())
        self.assertEqual([result.items.get(i, 0) for i in (1, 2, 3, 4)], [3, 4, 7, 0])

        ws = Workspace.open(target_path)
        plan = ws.plan_objects(objects, [o.index for o in objects], "k_0",
                               ImportOptions(include_dependencies=False))
        ws.apply_objects(plan, "k_0")
        out = self.tmp / "bf.dat"
        ws.save_copy(out)
        written = SaveFile.load(out).level("k_0").content().objects
        self.assertEqual(len(written), len(objects))
        self.assertTrue(written[0].startswith("1,"))

    def test_brainfuck_untranslatable_program_is_rejected(self):
        from gd_brainfuck_importer.json_loader import InputFormatError
        document = load_brainfuck_document(EXAMPLE_JSON)
        document["triggers"][0]["group"] = 10000   # fuera de 1..9999
        with self.assertRaises(InputFormatError) as ctx:
            brainfuck_objects(document)
        self.assertIn("No se puede convertir", str(ctx.exception))

    def test_brainfuck_validation(self):
        from gd_brainfuck_importer.json_loader import InputFormatError
        with self.assertRaises(InputFormatError):
            load_brainfuck_document(text='{"format": "otro", "items": [], "groups": [], "triggers": []}')
        with self.assertRaises(InputFormatError):
            load_brainfuck_document(text="[1, 2]")
        doc = load_brainfuck_document(text=EXAMPLE_JSON.read_text(encoding="utf-8"))
        self.assertEqual(doc["format"], "gd-brainfuck-triggers")


if __name__ == "__main__":
    unittest.main()
