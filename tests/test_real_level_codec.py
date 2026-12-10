
import unittest
from pathlib import Path

from gd_brainfuck_importer.level_codec import (
    decode_level_k4,
    encode_level_k4,
)


class TestRealLevelCodec(unittest.TestCase):

    def test_real_level_round_trip(self):
        path = Path("output/importer-test-k4-decoded.txt")
        original_content = path.read_text(encoding="utf-8")

        # Separar los datos del editor y los objetos reales.
        editor_data, objects_data = original_content.split(";", 1)

        from gd_brainfuck_importer.level_codec import LevelContent

        original = LevelContent(
            editor_data=editor_data,
            objects_data=objects_data,
        )

        # Codificar y descodificar.
        encoded = encode_level_k4(original)
        decoded = decode_level_k4(encoded)

        # Comprobar que no se pierde información.
        self.assertEqual(decoded, original)
        self.assertEqual(decoded.editor_data, editor_data)
        self.assertEqual(decoded.objects_data, objects_data)

        print("\n--- COMPROBACIÓN DEL NIVEL REAL ---")
        print("Objetos encontrados:", len(decoded.objects))
        print("Datos del editor conservados:", decoded.editor_data == editor_data)
        print("Objetos conservados:", decoded.objects_data == objects_data)
        print("Round-trip correcto:", decoded == original)


if __name__ == "__main__":
    unittest.main()
