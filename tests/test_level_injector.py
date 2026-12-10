
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from gd_brainfuck_importer.level_codec import LevelContent, decode_level_k4
from gd_brainfuck_importer.level_injector import (
    find_level,
    get_level_k4,
    inject_objects,
)
from gd_brainfuck_importer.save_manager import decode_save_file
from tests.support import (
    REAL_LEVEL_NAME,
    REAL_SAVE_ENV,
    load_real_level_content,
    real_save_path,
    write_synthetic_save,
)


class TestLevelInjector(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

        self.real_content = load_real_level_content()
        self.other_content = LevelContent(
            editor_data="kS38,1_0_2_0",
            objects_data="1,1,2,15,3,15;",
        )
        self.save_path = write_synthetic_save(
            self.tmp / "CCLocalLevels.dat",
            {
                "OTRO NIVEL": self.other_content,
                REAL_LEVEL_NAME: self.real_content,
            },
        )
        self.output_path = self.tmp / "out" / "CCLocalLevels_TEST.dat"

    def _read_level(self, path, name):
        root = ET.fromstring(decode_save_file(path))
        return decode_level_k4(get_level_k4(find_level(root, name)))

    def test_copy_save_without_changing_objects(self):
        original_bytes = self.save_path.read_bytes()

        result = inject_objects(
            save_path=self.save_path,
            output_path=self.output_path,
            level_name=REAL_LEVEL_NAME,
            new_objects=self.real_content.objects,
        )

        self.assertTrue(result["verified"])
        self.assertTrue(result["editor_data_preserved"])
        self.assertEqual(result["original_objects"], 8)
        self.assertEqual(result["new_objects"], 8)
        self.assertTrue(self.output_path.exists())

        # El guardado original no se toca.
        self.assertEqual(self.save_path.read_bytes(), original_bytes)
        self.assertEqual(
            self._read_level(self.output_path, REAL_LEVEL_NAME),
            self.real_content,
        )

    def test_injection_replaces_objects_of_target_level_only(self):
        new_objects = ["1,1817,2,15,3,15,80,1,77,3"]

        result = inject_objects(
            save_path=self.save_path,
            output_path=self.output_path,
            level_name=REAL_LEVEL_NAME,
            new_objects=new_objects,
        )

        self.assertEqual(result["new_objects"], 1)

        target = self._read_level(self.output_path, REAL_LEVEL_NAME)
        self.assertEqual(target.objects, new_objects)
        self.assertEqual(target.editor_data, self.real_content.editor_data)

        # El resto de niveles queda intacto.
        self.assertEqual(
            self._read_level(self.output_path, "OTRO NIVEL"),
            self.other_content,
        )

    def test_refuses_to_overwrite_original(self):
        with self.assertRaises(ValueError):
            inject_objects(
                save_path=self.save_path,
                output_path=self.save_path,
                level_name=REAL_LEVEL_NAME,
                new_objects=[],
            )

    def test_unknown_level_raises(self):
        with self.assertRaises(ValueError):
            inject_objects(
                save_path=self.save_path,
                output_path=self.output_path,
                level_name="NO EXISTE",
                new_objects=[],
            )
        self.assertFalse(self.output_path.exists())


class TestLevelInjectorRealSave(unittest.TestCase):
    """Prueba opcional con un guardado real indicado en GD_SAVE_PATH.

    El guardado real solo se lee; la copia se escribe en un directorio temporal.
    """

    def test_real_save_copy_without_changing_objects(self):
        save_path = real_save_path()
        if save_path is None:
            self.skipTest(f"Define {REAL_SAVE_ENV} para probar con un guardado real")

        root = ET.fromstring(decode_save_file(save_path))
        try:
            level = find_level(root, REAL_LEVEL_NAME)
        except ValueError:
            self.skipTest(f"El guardado no contiene el nivel {REAL_LEVEL_NAME}")
        original = decode_level_k4(get_level_k4(level))

        with tempfile.TemporaryDirectory() as tmp:
            output_path = Path(tmp) / "CCLocalLevels_TEST.dat"
            result = inject_objects(
                save_path=save_path,
                output_path=output_path,
                level_name=REAL_LEVEL_NAME,
                new_objects=original.objects,
            )

            self.assertTrue(result["verified"])
            self.assertTrue(result["editor_data_preserved"])
            self.assertEqual(result["original_objects"], result["new_objects"])


if __name__ == "__main__":
    unittest.main()
