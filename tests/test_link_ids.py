"""Clave 108 (identificador de enlace por nivel).

Evidencia: reports/fase1-comparacion-inject3.md. Los objetos son sintéticos.
"""

import unittest

from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.link_ids import (
    apply_link_remap,
    link_members,
    links_used,
    partial_links,
    plan_link_remap,
)
from gd_brainfuck_importer.object_importer import ImportOptions, build_plan


def objs(raws):
    return [LevelObject.parse(r, i) for i, r in enumerate(raws)]


# Origen: enlace 3 con dos objetos (0 y 1), enlace 7 con dos (2 y 3, solo
# se importa uno en algunos casos) y un objeto sin enlace.
SOURCE = objs([
    "1,216,2,15,3,15,108,3",
    "1,1270,2,45,3,15,108,3",
    "1,1,2,75,3,15,108,7",
    "1,1,2,105,3,15,108,7",
    "1,1,2,135,3,15",
])
# Destino: ya usa los enlaces 3 y 4.
TARGET = objs(["1,1,2,500,3,15,108,3", "1,1,2,530,3,15,108,4"])


class TestLinkIds(unittest.TestCase):

    def test_links_used_and_members(self):
        self.assertEqual(links_used(SOURCE), {3, 7})
        self.assertEqual(link_members(SOURCE), {3: [0, 1], 7: [2, 3]})
        self.assertEqual(links_used(objs(["1,1,108,0", "1,1,108,x"])), set())

    def test_remap_only_conflicts_and_keeps_sets(self):
        mapping = plan_link_remap(SOURCE[:2], TARGET)
        self.assertEqual(mapping, {3: 1})          # 1 es el primer libre
        remapped = apply_link_remap(SOURCE[:2], mapping)
        self.assertEqual([o.get("108") for o in remapped], ["1", "1"])
        self.assertEqual(SOURCE[0].get("108"), "3")  # el original no cambia
        self.assertEqual(plan_link_remap(SOURCE[2:4], TARGET), {})

    def test_partial_links(self):
        self.assertEqual(partial_links(SOURCE, [0, 1, 2]), {7: 1})
        self.assertEqual(partial_links(SOURCE, [0, 1, 2, 3]), {})


class TestPlanWithLinks(unittest.TestCase):

    def test_default_plan_renumbers_conflicting_links(self):
        plan = build_plan(SOURCE, [0, 1, 4], TARGET)
        self.assertEqual(plan.link_remap, {3: 1})
        self.assertEqual([o.get("108") for o in plan.objects_to_add], ["1", "1", None])
        self.assertTrue(any("Enlaces (108) renumerados" in line for line in plan.summary()))
        # Solo cambia 108: el resto del texto es igual.
        self.assertEqual(plan.objects_to_add[0].serialize(), "1,216,2,15,3,15,108,1")

    def test_without_conflict_text_is_identical(self):
        plan = build_plan(SOURCE, [2, 3], objs(["1,1,2,500,3,15"]))
        self.assertEqual(plan.link_remap, {})
        self.assertEqual([o.serialize() for o in plan.objects_to_add],
                         ["1,1,2,75,3,15,108,7", "1,1,2,105,3,15,108,7"])

    def test_disabled_remap_warns(self):
        plan = build_plan(SOURCE, [0], TARGET, ImportOptions(remap_links=False))
        self.assertEqual(plan.objects_to_add[0].get("108"), "3")
        self.assertTrue(any("quedarán enlazados" in w for w in plan.warnings))

    def test_partial_link_warning(self):
        plan = build_plan(SOURCE, [2], objs([]))
        self.assertTrue(any("108=7" in w for w in plan.warnings))


if __name__ == "__main__":
    unittest.main()
