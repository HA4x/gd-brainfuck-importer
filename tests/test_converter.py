import unittest

from gd_brainfuck_importer.converter import convert_triggers, trigger_coordinates
from gd_brainfuck_importer.gd_objects import serialize_gd_objects


class ConverterTests(unittest.TestCase):
    def test_coordinates_match_requested_formula_and_are_unique(self):
        positions = [trigger_coordinates(index) for index in range(51)]

        self.assertEqual(positions[0], (0, 0))
        self.assertEqual(positions[1], (30, 0))
        self.assertEqual(positions[10], (0, 30))
        self.assertEqual(len(set(positions)), 51)

    def test_supported_triggers_are_converted(self):
        triggers = [
            {"type": "Pickup", "item": 1, "count": 3, "override": True},
            {"type": "Spawn", "target": 2, "delay": 0.02},
            {"type": "Count", "item": 1, "target": 0, "mode": "larger", "spawn": 3, "multi": True},
        ]

        objects = convert_triggers(triggers)

        self.assertEqual(len(objects), 3)
        self.assertEqual((objects[0][2], objects[0][3]), (0, 0))
        self.assertEqual((objects[1][2], objects[1][3]), (30, 0))
        self.assertEqual((objects[2][2], objects[2][3]), (60, 0))

    def test_serialized_string_is_semicolon_separated(self):
        text = serialize_gd_objects([
            {1: 1817, 2: 0, 3: 0, 51: 1, 71: 3},
            {1: 1268, 2: 30, 3: 0, 51: 2, 62: 0.02},
        ])

        self.assertEqual(text.count(";"), 19)
        self.assertTrue(text.startswith("1;1817;2;0;3;0"))


if __name__ == "__main__":
    unittest.main()
