
import unittest

from gd_brainfuck_importer.converter import (
    convert_triggers,
    trigger_coordinates,
    triggers_to_gd_string,
)


class ConverterTests(unittest.TestCase):

    def test_coordinates_are_unique(self):
        coords = [
            trigger_coordinates(i)
            for i in range(20)
        ]
        self.assertEqual(len(coords), len(set(coords)))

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
            "target": 7,
            "delay": 0.5,
        }

        obj = convert_triggers([trigger])[0]

        self.assertEqual(obj[1], 1268)
        self.assertEqual(obj[51], 7)
        self.assertEqual(obj[63], 0.5)

    def test_spawn_without_delay(self):
        trigger = {
            "type": "Spawn",
            "target": 7,
        }

        obj = convert_triggers([trigger])[0]

        self.assertEqual(obj[51], 7)
        self.assertNotIn(63, obj)

    def test_count_conversion(self):
        trigger = {
            "type": "Count",
            "target": 7,
            "item": 1,
            "count": 5,
            "mode": "larger",
        }

        obj = convert_triggers([trigger])[0]

        self.assertEqual(obj[1], 1611)
        self.assertEqual(obj[51], 7)
        self.assertEqual(obj[80], 1)
        self.assertEqual(obj[77], 5)

        # La propiedad 57 todavía no está verificada.
        self.assertNotIn(57, obj)

    def test_serialization(self):
        triggers = [
            {
                "type": "Pickup",
                "item": 1,
                "count": 3,
            }
        ]

        result = triggers_to_gd_string(triggers)

        self.assertEqual(
            result,
            "1,1817,2,0,3,0,80,1,77,3;",
        )


if __name__ == "__main__":
    unittest.main()
