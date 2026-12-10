import math
import unittest

from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.shapes import SHAPES, UNIT, Param, SpikeSphere, free_spot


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
        x, y = free_spot(existing, SHAPES["platform"])
        self.assertGreaterEqual(x, 2145 + 15 + 60)
        self.assertEqual(x % 30, 0)
        self.assertEqual(y, 0)                                   # en el suelo
        self.assertEqual(free_spot([], SHAPES["sphere"]), (0.0, 90.0))   # flotando


def cells(generated, object_id=1):
    return sorted((round((p.x - 15) / UNIT), round((p.y - 15) / UNIT)) for p in generated.pieces
                  if p.object_id == object_id)


class TestCatalog(unittest.TestCase):

    def test_every_shape_with_defaults(self):
        for key, shape in SHAPES.items():
            with self.subTest(key):
                g = shape.generate(shape.defaults(), 300, 0)
                left, bottom, _r, _t = g.bounds()
                self.assertGreaterEqual(left, 300 - 0.01)
                self.assertGreaterEqual(bottom, -0.01)
                self.assertLess(left, 300 + UNIT)
                for raw in g.object_strings():
                    LevelObject.parse(raw)
                for p in g.pieces:
                    if p.object_id == 1:          # bloques en el centro de una celda
                        self.assertEqual((p.x - 15) % 30, 0)
                        self.assertEqual((p.y - 15) % 30, 0)

    def test_platform(self):
        g = SHAPES["platform"].generate({"width": 3, "height": 2, "spikes": "Encima y debajo"}, 0, 0)
        self.assertEqual(cells(g), [(0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (2, 2)])
        spikes = sorted((round(p.y), p.rotation) for p in g.pieces if p.object_id == 8)
        self.assertEqual(spikes, [(15, 180)] * 3 + [(105, 0)] * 3)
        hollow = SHAPES["platform"].generate({"width": 4, "height": 3, "fill": "Solo el borde"})
        self.assertEqual(len(cells(hollow)), 12 - 2)

    def test_spike_row_on_the_floor(self):
        g = SHAPES["spikes"].generate({"count": 3, "gap": 1}, 90, 0)
        self.assertEqual([p.serialize() for p in g.pieces],
                         ["1,8,2,105,3,15", "1,8,2,165,3,15", "1,8,2,225,3,15"])
        down = SHAPES["spikes"].generate({"count": 2, "direction": "Hacia abajo", "base": "Con bloques"})
        self.assertEqual(sorted(p.serialize() for p in down.pieces),
                         sorted(["1,8,2,15,3,15,6,180", "1,8,2,45,3,15,6,180", "1,1,2,15,3,45", "1,1,2,45,3,45"]))

    def test_stairs(self):
        up = SHAPES["stairs"].generate({"steps": 3, "step_width": 1})
        self.assertEqual(cells(up), [(0, 0), (1, 0), (1, 1), (2, 0), (2, 1), (2, 2)])
        down = SHAPES["stairs"].generate({"steps": 3, "step_width": 1, "direction": "Baja",
                                          "fill": "Solo los escalones"})
        self.assertEqual(cells(down), [(0, 2), (1, 1), (2, 0)])

    def test_pyramid(self):
        g = SHAPES["pyramid"].generate({"base": 5, "top": "Pincho en la cima"})
        self.assertEqual(len(cells(g)), 5 + 3 + 1)
        self.assertEqual([(round(p.x), round(p.y)) for p in g.pieces if p.object_id == 8], [(75, 105)])

    def test_disk(self):
        full = SHAPES["disk"].generate({"radius": 2})
        ring = SHAPES["disk"].generate({"radius": 2, "fill": "Solo el borde"})
        self.assertEqual(len(cells(full)), 21)
        self.assertLess(len(cells(ring)), 21)
        self.assertEqual(cells(full), sorted(set(cells(full))))

    def test_sphere_core_disk_stays_inside_the_spikes(self):
        g = SHAPES["sphere"].generate({"count": 24, "radius": 150, "core": "Círculo de bloques"}, 0, 90)
        blocks = [p for p in g.pieces if p.object_id == 1]
        spikes = [p for p in g.pieces if p.object_id == 8]
        cx = sum(p.x for p in spikes) / len(spikes)
        cy = sum(p.y for p in spikes) / len(spikes)
        self.assertGreater(len(blocks), 9)
        for b in blocks:
            corner = math.hypot(abs(b.x - cx) + 15, abs(b.y - cy) + 15)
            self.assertLessEqual(corner, 150 - 15 + 0.01)
        self.assertAlmostEqual((cx - 15) / 30, round((cx - 15) / 30))   # centro en una celda
        self.assertAlmostEqual((cy - 15) / 30, round((cy - 15) / 30))

    def test_sphere_matches_verified_one(self):
        g = SHAPES["sphere"].generate({"count": 16, "radius": 75})
        verified = SpikeSphere(x=g.pieces[0].x, y=g.pieces[0].y, radius=75, count=16).object_strings()
        self.assertEqual(g.object_strings(), verified)

    def test_text(self):
        g = SHAPES["text"].generate({"text": "Hola"}, 100, 90)
        self.assertEqual(len(g.pieces), 1)
        self.assertEqual(g.pieces[0].serialize().split(",")[:2], ["1", "914"])
        self.assertTrue(g.pieces[0].serialize().endswith(",31,SG9sYQ=="))

    def test_bad_values(self):
        for key, raw in (("platform", {"width": "abc"}), ("platform", {"width": 0}), ("spikes", {"count": 2.5}),
                         ("text", {"text": "  "}), ("platform", {"spikes": "otra"}),
                         ("platform", {"width": 300, "height": 40})):
            with self.subTest(key=key, raw=raw), self.assertRaises(ValueError):
                SHAPES[key].generate(raw)

    def test_warnings(self):
        self.assertTrue(SHAPES["sphere"].generate({"count": 8, "radius": 30}).warnings())
        self.assertFalse(SHAPES["sphere"].generate({"count": 16, "radius": 75}, 0, 90).warnings())
        self.assertTrue(any("suelo" in w for w in SHAPES["platform"].generate({}, 0, -30).warnings()))
        self.assertTrue(any("muchos" in w for w in
                            SHAPES["platform"].generate({"width": 100, "height": 25}).warnings()))

    def test_param_parsing(self):
        p = Param("r", "Radio", 1, "float", minimum=0, maximum=10)
        self.assertEqual(p.parse("2,5"), 2.5)
        with self.assertRaises(ValueError):
            p.parse("11")

if __name__ == "__main__":
    unittest.main()
