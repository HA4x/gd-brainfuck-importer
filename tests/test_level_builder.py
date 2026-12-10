
import unittest

from gd_brainfuck_importer.level_builder import (
    build_level_objects,
    build_level_from_triggers,
    append_level_objects,
)


class LevelBuilderTests(unittest.TestCase):

    def test_build_level_objects(self):
        objects = [
            {1: 1817, 2: 0, 3: 0},
            {1: 1268, 2: 30, 3: 0},
        ]

        result = build_level_objects(objects)

        self.assertEqual(
            result,
            "1,1817,2,0,3,0;1,1268,2,30,3,0;"
        )

    def test_build_level_from_triggers(self):
        triggers = [
            {"type": "Pickup", "item": 1, "count": 3}
        ]

        result = build_level_from_triggers(triggers)

        self.assertIn("1,1817", result)
        self.assertIn("80,1", result)
        self.assertIn("77,3", result)

    def test_append_level_objects(self):
        existing = "1,1,2,345,3,75,155,1"
        new_objects = [{1: 1817, 2: 525, 3: 75}]

        result = append_level_objects(existing, new_objects)

        self.assertEqual(
            result,
            "1,1,2,345,3,75,155,1;1,1817,2,525,3,75;"
        )


if __name__ == "__main__":
    unittest.main()
