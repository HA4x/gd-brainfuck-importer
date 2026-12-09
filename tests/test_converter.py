import unittest

from gd_brainfuck_importer.converter import (
    convert_triggers,
    trigger_coordinates,
)
from gd_brainfuck_importer.gd_objects import serialize_gd_objects


class ConverterTests(unittest.TestCase):

    def test_coordinates_are_unique(self):
        positions = [trigger_coordinates(i) for i in range(51)]

        self.assertEqual(positions[0], (0, 0))
        self.assertEqual(positions[1], (30, 0))
        self.assertEqual(positions[10], (0, 30))
        self.assertEqual(len(set(positions)), 51)

    def test_pickup_conversion(self):
        trigger = {
            "type": "Pickup",
            "item": 1,
            "count": 3,
        }

        obj = convert_triggers([trigger])[0]

        self.assertEqual(obj[1], 1817)
        self.assertEqual(obj[80], 1)
        self.assertEqual(obj[77], 3)

    def test_spawn_conversion(self):
        trigger = {
            "type": "Spawn",
            "target": 2,
            "delay": 0.02,
        }

        obj = convert_triggers([trigger])[0]

        self.assertEqual(obj[1], 1268)
        self.assertEqual(obj[51], 2)
        self.assertEqual(obj[63], 0.02)

    def test_count_conversion(self):
        trigger = {
            "type": "Count",
            "item": 1,
            "target": 0,
            "mode": "larger",
        }

        obj = convert_triggers([trigger])[0]

        self.assertEqual(obj[1], 1611)
        self.assertEqual(obj[80], 1)
        self.assertEqual(obj[51], 0)
        self.assertEqual(obj[57], 2)

    def test_serialization(self):
        objects = [
            {1: 1817, 2: 0, 3: 0},
            {1: 1268, 2: 30, 3: 0},
        ]

        result = serialize_gd_objects(objects)

        self.assertEqual(
            result,
            "1,1817,2,0,3,0;1,1268,2,30,3,0;"
        )


if __name__ == "__main__":
    unittest.main()