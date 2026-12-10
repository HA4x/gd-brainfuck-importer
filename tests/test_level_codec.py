
import unittest

from gd_brainfuck_importer.level_codec import (
    LevelContent,
    decode_level_k4,
    encode_level_k4,
)


class TestLevelCodec(unittest.TestCase):

    def test_round_trip(self):
        original = LevelContent(
            editor_data="kS38,1_40_2_125",
            objects_data="1,1,2,345,3,75;",
        )

        encoded = encode_level_k4(original)
        decoded = decode_level_k4(encoded)

        self.assertEqual(decoded, original)

    def test_editor_data_is_preserved(self):
        original = LevelContent(
            editor_data="EDITOR_DATA_EXAMPLE",
            objects_data="1,1817,2,525;",
        )

        modified = original.replace_objects([
            "1,1817,2,555",
            "1,1268,2,585",
        ])

        self.assertEqual(modified.editor_data, original.editor_data)
        self.assertEqual(len(modified.objects), 2)

    def test_empty_objects(self):
        original = LevelContent(
            editor_data="EDITOR_DATA",
            objects_data="",
        )

        encoded = encode_level_k4(original)
        decoded = decode_level_k4(encoded)

        self.assertEqual(decoded.editor_data, "EDITOR_DATA")
        self.assertEqual(decoded.objects, [])


if __name__ == "__main__":
    unittest.main()
