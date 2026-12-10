"""Tests de ref_analysis.

Todos los objetos son SINTÉTICOS y usan claves inventadas (9001, 9002…):
no representan claves reales de Geometry Dash.
"""

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import ref_analysis
from gd_brainfuck_importer.level_codec import LevelContent, parse_level_text
from gd_brainfuck_importer.ref_analysis import (
    AMBIGUOUS,
    CONFIRMED,
    FOUND,
    MISSING,
    NO_DATA,
    REFUTED,
    analyze,
    check_x_order,
    compare_with_base,
    diff_properties,
    format_markdown,
    identify_cases,
    parse_gd_object,
    parse_level_objects,
    parse_spec,
    sort_by_position,
    unidentified_objects,
)
from tests.support import write_synthetic_save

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


def results_by_key(analysis):
    return {(r.case_id, r.hypothesis.key): r for r in analysis.hypotheses}


def spec_with(cases):
    return parse_spec({"level": "SYNTH REF",
                       "ignored_keys": {"2": "X", "3": "Y"},
                       "cases": cases})


class TestHypotheses(unittest.TestCase):

    def test_difference_confirmed(self):
        spec = parse_spec(SPEC_DATA)
        analysis = analyze(spec, level_from(OBJ_BASE, OBJ_OPTION))
        result = results_by_key(analysis)[("S2", "9003")]
        self.assertEqual(result.status, CONFIRMED)

    def test_difference_wrong_value_is_refuted(self):
        spec = parse_spec(SPEC_DATA)
        option = "1,5000,2,135,3,15,9001,702,9002,7,9003,2"
        result = results_by_key(analyze(spec, level_from(OBJ_BASE, option)))
        self.assertEqual(result[("S2", "9003")].status, REFUTED)

    def test_difference_in_other_key_is_refuted(self):
        spec = parse_spec(SPEC_DATA)
        option = "1,5000,2,135,3,15,9001,702,9002,7,9050,1"
        result = results_by_key(analyze(spec, level_from(OBJ_BASE, option)))
        self.assertEqual(result[("S2", "9003")].status, REFUTED)
        self.assertIn("+9050=1", result[("S2", "9003")].evidence)

    def test_ambiguous_difference_has_no_data(self):
        spec = parse_spec(SPEC_DATA)
        option = "1,5000,2,135,3,15,9001,702,9002,7,9003,1,9050,1"
        result = results_by_key(analyze(spec, level_from(OBJ_BASE, option)))
        self.assertEqual(result[("S2", "9003")].status, NO_DATA)

    def test_no_difference_has_no_data(self):
        spec = parse_spec(SPEC_DATA)
        option = "1,5000,2,135,3,15,9001,702,9002,7"
        result = results_by_key(analyze(spec, level_from(OBJ_BASE, option)))
        self.assertEqual(result[("S2", "9003")].status, NO_DATA)

    def test_same_as_base_has_no_data(self):
        spec = spec_with([
            {"id": "S1", "marker": "701"},
            {"id": "S2", "marker": "702", "base": "S1",
             "hypotheses": [{"key": "9003", "value": "1", "meaning": "x"}]},
        ])
        base = "1,5000,2,105,9001,701,9003,1"
        option = "1,5000,2,135,9001,702,9003,1,9050,4"
        result = results_by_key(analyze(spec, level_from(base, option)))
        self.assertEqual(result[("S2", "9003")].status, NO_DATA)

    def test_missing_case_or_base_has_no_data(self):
        spec = parse_spec(SPEC_DATA)
        result = results_by_key(analyze(spec, level_from(OBJ_OPTION)))
        self.assertEqual(result[("S2", "9003")].status, NO_DATA)
        self.assertIn("base S1", result[("S2", "9003")].evidence)

        spec = spec_with([{"id": "S1", "marker": "701",
                           "hypotheses": [{"key": "1", "value": "5000"}]}])
        result = results_by_key(analyze(spec, level_from(OBJ_OTHER)))
        self.assertEqual(result[("S1", "1")].status, NO_DATA)

    def test_absolute_hypotheses(self):
        spec = spec_with([{"id": "S1", "marker": "701", "hypotheses": [
            {"key": "1", "value": "5000", "meaning": "objeto"},
            {"key": "9001", "value": "701", "meaning": "item"},
            {"key": "9002", "value": "7", "meaning": "cantidad"},
            {"key": "9099", "value": "7", "meaning": "clave equivocada"},
            {"key": "9098", "value": "55", "meaning": "sin rastro"},
            {"key": "1", "value": "4999", "meaning": "objeto equivocado"},
        ]}])
        statuses = [r.status for r in analyze(spec, level_from(OBJ_BASE)).hypotheses]
        self.assertEqual(
            statuses,
            [CONFIRMED, CONFIRMED, CONFIRMED, REFUTED, NO_DATA, REFUTED],
        )

    def test_absolute_repeated_value_has_no_data(self):
        spec = spec_with([{"id": "S1", "marker": "701", "hypotheses": [
            {"key": "9002", "value": "7", "meaning": "cantidad"}]}])
        obj = "1,5000,2,105,9001,701,9002,7,9010,7"
        result = analyze(spec, level_from(obj)).hypotheses[0]
        self.assertEqual(result.status, NO_DATA)


class TestReport(unittest.TestCase):

    def test_markdown_sections(self):
        spec = parse_spec(SPEC_DATA)
        analysis = analyze(
            spec,
            level_from(OBJ_BASE, OBJ_OPTION, OBJ_NEGATIVE, OBJ_OTHER),
            source="sintetico.txt",
        )
        text = format_markdown(analysis)

        self.assertIn("# Informe de referencia · SYNTH REF", text)
        self.assertIn("## 1. Observado en el nivel", text)
        self.assertIn("## 2. Hipótesis", text)
        self.assertIn("## 3. Avisos", text)
        self.assertIn("| S4 | no encontrada (opcional) |", text)
        self.assertIn("| aparece | 9003 | — | 1 |", text)
        self.assertIn("| cambia | 9002 | 7 | -3 |", text)
        self.assertIn("**confirmada**", text)
        self.assertIn("| 4 | 300 | 15 | 4000 |", text)
        # Las hipótesis no aparecen en la parte observada.
        observed = text.split("## 2. Hipótesis")[0]
        self.assertNotIn("confirmada", observed)

    def test_missing_required_case_is_warned(self):
        spec = parse_spec(SPEC_DATA)
        analysis = analyze(spec, level_from(OBJ_BASE))
        self.assertTrue(any(w.startswith("S2:") for w in analysis.warnings))
        self.assertFalse(any(w.startswith("S4:") for w in analysis.warnings))


class TestRealSpecFile(unittest.TestCase):

    def test_bf_keys_ref_definition_is_valid(self):
        spec = ref_analysis.load_spec(ref_analysis.DEFAULT_CASES)
        self.assertEqual(spec.level, "BF KEYS REF")
        self.assertEqual([c.id for c in spec.cases],
                         ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "C1", "C2", "C3",
                          "D1", "D2", "E1", "E2", "E3"])
        self.assertTrue(spec.case("A4").optional)
        for case in spec.cases[1:4]:
            self.assertEqual(case.base, "A1")
        seen = set()
        for case in spec.cases:
            # Cada base existe y aparece antes que el caso que la usa.
            if case.base is not None:
                self.assertIn(case.base, seen, case.id)
            seen.add(case.id)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestCli(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

        self.cases = self.tmp / "cases.json"
        self.cases.write_text(json.dumps(SPEC_DATA), encoding="utf-8")
        self.decoded = self.tmp / "decoded.txt"
        self.decoded.write_text(
            "kS38,editor;" + ";".join([OBJ_BASE, OBJ_OPTION, OBJ_NEGATIVE]) + ";",
            encoding="utf-8",
        )

    def run_main(self, *argv):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = ref_analysis.main(list(argv))
        return code, stdout.getvalue()

    def test_decoded_input_is_not_modified(self):
        before = digest(self.decoded)
        output = self.tmp / "out" / "report.md"
        code, out = self.run_main("--decoded", str(self.decoded),
                                  "--cases", str(self.cases),
                                  "--output", str(output))
        self.assertEqual(code, 0)
        self.assertIn("Pruebas identificadas: 3 de 4", out)
        self.assertIn("1 confirmadas", out)
        self.assertIn("| aparece | 9003 | — | 1 |", output.read_text(encoding="utf-8"))
        self.assertEqual(digest(self.decoded), before)

    def test_save_input_is_not_modified(self):
        save = write_synthetic_save(
            self.tmp / "CCLocalLevels.dat",
            {"SYNTH REF": level_from(OBJ_BASE, OBJ_OPTION)},
        )
        before = digest(save)
        output = self.tmp / "report.md"
        code, out = self.run_main("--save", str(save),
                                  "--cases", str(self.cases),
                                  "--output", str(output))
        self.assertEqual(code, 0)
        self.assertIn("Pruebas identificadas: 2 de 4", out)
        self.assertEqual(digest(save), before)

    def test_unknown_level_in_save(self):
        save = write_synthetic_save(self.tmp / "CCLocalLevels.dat",
                                    {"OTRO": level_from(OBJ_BASE)})
        code, out = self.run_main("--save", str(save), "--cases", str(self.cases),
                                  "--output", str(self.tmp / "r.md"))
        self.assertEqual(code, 1)

    def test_output_cannot_overwrite_inputs(self):
        before = digest(self.decoded)
        for output in (self.decoded, self.tmp / "CCLocalLevels.dat",
                       self.tmp / "report.txt"):
            with self.subTest(output=output):
                code, out = self.run_main("--decoded", str(self.decoded),
                                          "--cases", str(self.cases),
                                          "--output", str(output))
                self.assertEqual(code, 1)
        self.assertEqual(digest(self.decoded), before)
        self.assertFalse((self.tmp / "CCLocalLevels.dat").exists())

    def test_output_cannot_be_an_input_md(self):
        decoded_md = self.tmp / "decoded.md"
        decoded_md.write_text(self.decoded.read_text(encoding="utf-8"),
                              encoding="utf-8")
        before = digest(decoded_md)
        code, out = self.run_main("--decoded", str(decoded_md),
                                  "--cases", str(self.cases),
                                  "--output", str(decoded_md))
        self.assertEqual(code, 1)
        self.assertEqual(digest(decoded_md), before)

    def test_missing_input(self):
        code, out = self.run_main("--decoded", str(self.tmp / "no.txt"),
                                  "--cases", str(self.cases),
                                  "--output", str(self.tmp / "r.md"))
        self.assertEqual(code, 1)
        self.assertIn("No se encontró", out)

    def test_default_output_name(self):
        spec = ref_analysis.load_spec(ref_analysis.DEFAULT_CASES)
        self.assertEqual(
            ref_analysis.default_output(spec),
            Path("output") / "bf-keys-ref-report.md",
        )


if __name__ == "__main__":
    unittest.main()
