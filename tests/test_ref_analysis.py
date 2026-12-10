"""Tests de ref_analysis.

Todos los objetos son SINTÉTICOS y usan claves inventadas (9001, 9002…):
no representan claves reales de Geometry Dash.
"""

import unittest

from gd_brainfuck_importer.level_codec import LevelContent, parse_level_text
from gd_brainfuck_importer.ref_analysis import (
    AMBIGUOUS,
    FOUND,
    MISSING,
    check_x_order,
    compare_with_base,
    diff_properties,
    identify_cases,
    parse_gd_object,
    parse_level_objects,
    parse_spec,
    sort_by_position,
    unidentified_objects,
)

# Claves inventadas: 9001 = "item", 9002 = "cantidad", 9003 = "opción".
OBJ_BASE = "1,5000,2,105,3,15,9001,701,9002,7"
OBJ_OPTION = "1,5000,2,135,3,15,9001,702,9002,7,9003,1"
OBJ_NEGATIVE = "1,5000,2,165,3,15,9001,703,9002,-3"
OBJ_OTHER = "1,4000,2,300,3,15"

SPEC_DATA = {
    "level": "SYNTH REF",
    "ignored_keys": {"2": "posición X", "3": "posición Y"},
    "cases": [
        {"id": "S1", "marker": "701"},
        {"id": "S2", "marker": "702", "base": "S1",
         "hypotheses": [{"key": "9003", "value": "1", "meaning": "opción"}]},
        {"id": "S3", "marker": "703", "base": "S1"},
        {"id": "S4", "marker": "704", "base": "S1", "optional": True},
    ],
}


def level_from(*objects: str) -> LevelContent:
    return parse_level_text("kS38,editor;" + ";".join(objects) + ";")


class TestParseObject(unittest.TestCase):

    def test_values_are_kept_as_text(self):
        obj = parse_gd_object("1,5000,2,10.50,9002,-3,9004,1.2")
        self.assertEqual(
            obj.properties,
            {"1": "5000", "2": "10.50", "9002": "-3", "9004": "1.2"},
        )
        self.assertEqual(obj.x, 10.5)
        self.assertIsNone(obj.y)
        self.assertEqual(obj.warnings, ())

    def test_odd_number_of_parts_warns(self):
        obj = parse_gd_object("1,5000,2")
        self.assertEqual(obj.properties, {"1": "5000"})
        self.assertEqual(len(obj.warnings), 1)

    def test_repeated_key_keeps_first(self):
        obj = parse_gd_object("1,5000,9001,1,9001,2")
        self.assertEqual(obj.properties["9001"], "1")
        self.assertEqual(len(obj.warnings), 1)

    def test_level_objects_skip_empty_and_whitespace(self):
        content = parse_level_text("kS38,editor;" + OBJ_BASE + ";\n")
        objects = parse_level_objects(content)
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0].properties["9001"], "701")

    def test_sort_by_position(self):
        objects = parse_level_objects(level_from(
            "1,1,2,30,3,5", "1,2,3,5", "1,3,2,10,3,9", "1,4,2,10,3,1",
        ))
        ordered = [o.properties["1"] for o in sort_by_position(objects)]
        self.assertEqual(ordered, ["4", "3", "1", "2"])


class TestParseSpec(unittest.TestCase):

    def test_valid_spec(self):
        spec = parse_spec(SPEC_DATA)
        self.assertEqual(spec.level, "SYNTH REF")
        self.assertEqual([c.id for c in spec.cases], ["S1", "S2", "S3", "S4"])
        self.assertEqual(spec.case("S2").hypotheses[0].key, "9003")
        self.assertTrue(spec.case("S4").optional)

    def test_invalid_specs(self):
        bad = [
            {"level": "X", "cases": []},
            {"level": "X", "cases": [{"id": "A", "marker": ""}]},
            {"level": "X", "cases": [{"id": "A", "marker": "1"},
                                     {"id": "A", "marker": "2"}]},
            {"level": "X", "cases": [{"id": "A", "marker": "1"},
                                     {"id": "B", "marker": "1"}]},
            {"level": "X", "cases": [{"id": "A", "marker": "1", "base": "B"},
                                     {"id": "B", "marker": "2"}]},
            {"level": "X", "cases": [{"id": "A", "marker": "1",
                                      "hypotheses": ["9001"]}]},
        ]
        for data in bad:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    parse_spec(data)


class TestIdentification(unittest.TestCase):

    def setUp(self):
        self.spec = parse_spec(SPEC_DATA)

    def test_identify_by_marker(self):
        objects = parse_level_objects(
            level_from(OBJ_OTHER, OBJ_NEGATIVE, OBJ_BASE, OBJ_OPTION)
        )
        result = {i.case.id: i for i in identify_cases(self.spec, objects)}

        self.assertEqual(result["S1"].status, FOUND)
        self.assertEqual(result["S1"].marker_keys, ("9001",))
        self.assertEqual(result["S3"].obj.properties["9002"], "-3")
        self.assertEqual(result["S4"].status, MISSING)

        others = unidentified_objects(objects, list(result.values()))
        self.assertEqual([o.properties["1"] for o in others], ["4000"])

    def test_position_values_never_act_as_marker(self):
        # X = 701 no debe identificar S1: la posición se ignora.
        objects = parse_level_objects(level_from("1,5000,2,701,3,15"))
        result = identify_cases(self.spec, objects)
        self.assertEqual(result[0].status, MISSING)

    def test_duplicate_marker_is_ambiguous(self):
        objects = parse_level_objects(level_from(OBJ_BASE, "1,5000,2,400,9001,701"))
        result = identify_cases(self.spec, objects)
        self.assertEqual(result[0].status, AMBIGUOUS)
        self.assertIsNone(result[0].obj)
        self.assertEqual(len(result[0].candidates), 2)

    def test_x_order_is_only_a_check(self):
        # S2 está a la izquierda de S1: se avisa, pero la identificación
        # sigue siendo por marcador.
        swapped_base = "1,5000,2,200,3,15,9001,701,9002,7"
        objects = parse_level_objects(level_from(swapped_base, OBJ_OPTION))
        result = identify_cases(self.spec, objects)

        self.assertEqual(result[0].obj.properties["2"], "200")
        warnings = check_x_order(result)
        self.assertEqual(len(warnings), 1)
        self.assertIn("S2 → S1", warnings[0])

    def test_x_order_ok_and_same_x(self):
        objects = parse_level_objects(level_from(OBJ_BASE, OBJ_OPTION))
        self.assertEqual(check_x_order(identify_cases(self.spec, objects)), [])

        same_x = "1,5000,2,105,3,45,9001,702"
        objects = parse_level_objects(level_from(OBJ_BASE, same_x))
        warnings = check_x_order(identify_cases(self.spec, objects))
        self.assertTrue(any("Misma X" in w for w in warnings))


class TestDiff(unittest.TestCase):

    def test_added_removed_changed(self):
        diff = diff_properties(
            {"1": "5", "2": "10", "9001": "a", "9002": "7"},
            {"1": "5", "2": "40", "9002": "-3", "9003": "1"},
            ignored_keys=("2",),
        )
        self.assertEqual(diff.added, {"9003": "1"})
        self.assertEqual(diff.removed, {"9001": "a"})
        self.assertEqual(diff.changed, {"9002": ("7", "-3")})
        self.assertEqual(diff.ignored, ("2",))
        self.assertEqual(diff.new_values(), {"9003": "1", "9002": "-3"})
        self.assertFalse(diff.is_empty())

    def test_compare_with_base_ignores_position_and_markers(self):
        spec = parse_spec(SPEC_DATA)
        objects = parse_level_objects(level_from(OBJ_BASE, OBJ_OPTION, OBJ_NEGATIVE))
        result = {i.case.id: i for i in identify_cases(spec, objects)}

        option = compare_with_base(result["S2"], result["S1"], spec.ignored_keys)
        self.assertEqual(option.added, {"9003": "1"})
        self.assertEqual(option.removed, {})
        self.assertEqual(option.changed, {})

        negative = compare_with_base(result["S3"], result["S1"], spec.ignored_keys)
        self.assertEqual(negative.changed, {"9002": ("7", "-3")})

        self.assertIsNone(
            compare_with_base(result["S4"], result["S1"], spec.ignored_keys)
        )


if __name__ == "__main__":
    unittest.main()
