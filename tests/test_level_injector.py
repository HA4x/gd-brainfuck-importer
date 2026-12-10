
import unittest
from pathlib import Path

from gd_brainfuck_importer.level_injector import inject_objects
from gd_brainfuck_importer.save_manager import decode_save_file
from gd_brainfuck_importer.level_codec import decode_level_k4
from gd_brainfuck_importer.level_injector import find_level, get_level_k4
import xml.etree.ElementTree as ET


class TestLevelInjector(unittest.TestCase):

    def test_copy_save_without_changing_objects(self):
        save_path = (
            Path.home()
            / "AppData"
            / "Local"
            / "GeometryDash"
            / "CCLocalLevels.dat"
        )

        output_path = Path("output/CCLocalLevels_TEST.dat")

        if not save_path.exists():
            self.skipTest("No se encontró CCLocalLevels.dat")

        # Leer los objetos originales.
        xml_data = decode_save_file(save_path)
        root = ET.fromstring(xml_data)
        level = find_level(root, "IMPORTER TEST")
        original = decode_level_k4(get_level_k4(level))

        # Generar una copia conservando los mismos objetos.
        result = inject_objects(
            save_path=save_path,
            output_path=output_path,
            level_name="IMPORTER TEST",
            new_objects=original.objects,
        )

        print("\n--- RESULTADO DE INYECCIÓN ---")
        print(result)

        self.assertTrue(result["verified"])
        self.assertTrue(result["editor_data_preserved"])
        self.assertEqual(
            result["original_objects"],
            result["new_objects"],
        )
        self.assertTrue(output_path.exists())


if __name__ == "__main__":
    unittest.main()
