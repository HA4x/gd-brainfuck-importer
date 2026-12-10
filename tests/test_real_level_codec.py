
import unittest

from gd_brainfuck_importer.level_codec import (
    decode_k4_text,
    decode_level_k4,
    encode_level_k4,
)
from tests.support import REAL_LEVEL_FIXTURE, load_real_level_content


class TestRealLevelCodec(unittest.TestCase):

    def test_real_level_round_trip(self):
        # Contenido real del nivel IMPORTER TEST, versionado en tests/fixtures.
        original_content = REAL_LEVEL_FIXTURE.read_text(encoding="utf-8")
        original = load_real_level_content()

        editor_data, objects_data = original_content.split(";", 1)

        # Codificar y descodificar.
        encoded = encode_level_k4(original)
        decoded = decode_level_k4(encoded)

        # Comprobar que no se pierde información.
        self.assertEqual(decoded, original)
        self.assertEqual(decoded.editor_data, editor_data)
        self.assertEqual(decoded.objects_data, objects_data)
        self.assertEqual(decode_k4_text(encoded), original_content)
        self.assertEqual(len(decoded.objects), 8)


if __name__ == "__main__":
    unittest.main()
