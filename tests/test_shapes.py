import math
import unittest

from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.shapes import SpikeSphere, free_spot


class TestSpikeSphere(unittest.TestCase):

    def test_matches_verified_inject22b(self):
        # Esfera A de inject22b, vista en GD 2.2 con todas las puntas hacia fuera.
        items = SpikeSphere(x=330, y=660, radius=75, count=16).object_strings()
        self.assertEqual(items[0], "1,1,2,330,3,660")
        self.assertEqual(items[1], "1,8,2,405,3,660,6,90")       # a la derecha → apunta a la derecha
        self.assertEqual(items[2], "1,8,2,399.29,3,688.7,6,67.5")
        self.assertEqual(items[5], "1,8,2,330,3,735")             # arriba → sin giro
        self.assertEqual(items[13], "1,8,2,330,3,585,6,180")       # abajo → hacia abajo
        self.assertEqual(len(items), 17)

    def test_without_block_and_phase(self):
        items = SpikeSphere(x=0, y=0, radius=60, count=4, center_block=False, phase=45).object_strings()
        self.assertEqual(len(items), 4)
        self.assertTrue(all(i.startswith("1,8,") for i in items))
        self.assertEqual(items[0], "1,8,2,42.43,3,42.43,6,45")

    def test_every_spike_points_outwards(self):
        sphere = SpikeSphere(x=500, y=500, radius=100, count=13, phase=7)
        for x, y, rotation in sphere.spikes():
            a = math.radians(rotation)
            pointing = (math.sin(a), math.cos(a))            # giro horario del vector «arriba»
            outward = ((x - 500) / 100, (y - 500) / 100)
            self.assertAlmostEqual(pointing[0] * outward[0] + pointing[1] * outward[1], 1.0, places=6)

    def test_objects_parse(self):
        objects = SpikeSphere().objects()
        self.assertEqual([o.index for o in objects], list(range(17)))
        self.assertEqual(objects[1].object_id, "8")

    def test_validation(self):
        for bad in (dict(count=0), dict(count=361), dict(radius=0), dict(x=math.nan)):
            with self.assertRaises(ValueError):
                SpikeSphere(**bad).object_strings()

    def test_warnings(self):
        self.assertEqual(SpikeSphere(x=330, y=660, radius=75, count=16).warnings(), [])
        self.assertTrue(SpikeSphere(x=540, y=660, radius=30, count=8).warnings())    # la B se montaba
        self.assertTrue(any("suelo" in w for w in SpikeSphere(y=40).warnings()))

    def test_free_spot_is_right_of_everything(self):
        existing = [LevelObject.parse("1,1,2,2145,3,15", 0), LevelObject.parse("1,914,2,45,3,315", 1)]
        x, y = free_spot(existing, 75)
        self.assertGreaterEqual(x - 90, 2145 + 15)
        self.assertEqual((x - 15) % 30, 0)
        self.assertEqual((y - 15) % 30, 0)
        self.assertEqual(free_spot([], 75), (135.0, 225.0))


if __name__ == "__main__":
    unittest.main()
