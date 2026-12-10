"""Importación de varios objetos y comparación con la evidencia de GD.

Datos sintéticos: los objetos imitan el formato de los guardados reales,
pero no confirman el significado de ninguna clave.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import import_check
from gd_brainfuck_importer.import_check import (
    CONTROL_OBJECT,
    build_sample_import,
    compare_evidence,
    compare_objects,
    describe_order,
    diff_editor_data,
    possible_matches,
    section_order,
    eligible,
    grid_positions,
    pick_sample,
    verify_build,
)
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_objects import LevelObject, parse_objects
from gd_brainfuck_importer.safe_io import sha256_file
from gd_brainfuck_importer.save_file import SaveFile
from gd_brainfuck_importer.save_format import encode_save_bytes
from tests.support import build_save_xml, write_synthetic_save

SOURCE_OBJECTS = [
    "1,1268,2,15,3,15,51,7",                                  # 0 trigger: excluido
    "1,216,2,977.5,3,45,5,1,20,3,6,90,21,7,22,7,32,0.75",     # 1 rotación+escala, colores
    "1,1220,2,885,3,165,57,10.31,21,1",                       # 2 varios grupos
    "1,1011,2,3270,3,90,41,1,43,0a1a0.7a0a0,24,7,25,-4,20,6", # 3 HSV + capas
    "1,1270,2,240,3,8.5,4,1,5,1",                             # 4 volteos
    "1,657,2,247.5,3,22.5,61,4",                              # 5 capa de editor 2
    "1,914,2,894.5,3,195,31,cg==",                            # 6 texto
    "1,1292,2,875,3,-7.5,103,1,108,33",                       # 7 claves 103/108
    "1,31,2,0,3,0",                                           # 8 start pos: excluido
    "1,5,2,10,3,10,80,2",                                     # 9 con 80: excluido
]
SOURCE = LevelContent("kS38,1_0", ";".join(SOURCE_OBJECTS) + ";")
TARGET = LevelContent("kS38,1_40", "", has_separator=True)
OTHER = LevelContent("kS38,1_1", "1,1,2,15,3,15;")


def objs(raws):
    return [LevelObject.parse(r, i) for i, r in enumerate(raws)]


class TestSelection(unittest.TestCase):

    def test_eligibility(self):
        source = objs(SOURCE_OBJECTS)
        self.assertFalse(eligible(source[0]))   # trigger
        self.assertFalse(eligible(source[8]))   # Start Pos
        self.assertFalse(eligible(source[9]))   # clave 80
        self.assertTrue(eligible(source[1]))
        self.assertFalse(eligible(LevelObject.parse("1,1,2,3,9")))       # sobrante
        self.assertFalse(eligible(LevelObject.parse("1,1,2,3,3,4,2,5")))  # clave repetida

    def test_pick_one_object_per_feature(self):
        picks, missing = pick_sample(objs(SOURCE_OBJECTS))
        names = {p.feature.name: p.obj.index for p in picks}
        self.assertEqual(names["rotación y escala"], 1)
        self.assertEqual(names["varios grupos"], 2)
        # El objeto 1 también tiene 21/22, pero ya se usó: no se repite.
        self.assertIn("dos canales de color", missing)
        self.assertEqual(names["texto"], 6)
        self.assertEqual(names["claves 103/108"], 7)
        # Ningún objeto se repite.
        self.assertEqual(len({p.obj.index for p in picks}), len(picks))
        self.assertIn("bloque básico", missing)

    def test_grid_positions_include_half_cells(self):
        self.assertEqual(
            grid_positions(5),
            [(165, 105), (285, 105), (405, 105), (532.5, 105), (645, 105)],
        )


class SyntheticSave(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.input = write_synthetic_save(self.tmp / "copia.dat", {
            "PRUEBA": TARGET, "ORIGEN": SOURCE, "OTRO": OTHER,
        })
        self.output = self.tmp / "out.dat"


class TestBuildAndVerify(SyntheticSave):

    def test_build_keeps_everything_but_position(self):
        digest = sha256_file(self.input)
        build = build_sample_import(self.input, "PRUEBA", "ORIGEN", self.output)
        self.assertEqual(sha256_file(self.input), digest)

        written = SaveFile.load(self.output).level("k_0").content().objects
        self.assertEqual(written[0], "1,1,2,165,3,105")       # control
        self.assertEqual(len(written), len(build.expected))
        source = objs(SOURCE_OBJECTS)
        for pick, raw in zip(build.picks[1:], written[1:]):
            new = LevelObject.parse(raw)
            original = source[pick.obj.index]
            # Mismas claves, mismo orden, mismos valores salvo X/Y.
            self.assertEqual(new.keys(), original.keys())
            for (k1, v1), (k2, v2) in zip(original.pairs, new.pairs):
                if k1 not in ("2", "3"):
                    self.assertEqual((k1, v1), (k2, v2))
        positions = [(LevelObject.parse(r).get("2"), LevelObject.parse(r).get("3")) for r in written]
        self.assertIn(("532.5", "105"), positions)

        checks = verify_build(self.input.read_bytes(), self.output.read_bytes(),
                              build.target_slot, build.expected)
        self.assertTrue(all(c.ok for c in checks), [c.text for c in checks if not c.ok])

    def test_verify_detects_tampering(self):
        build = build_sample_import(self.input, "PRUEBA", "ORIGEN", self.output)
        tampered = build.expected[:-1]  # falta un objeto
        checks = verify_build(self.input.read_bytes(), self.output.read_bytes(),
                              build.target_slot, tampered)
        self.assertFalse(all(c.ok for c in checks))

        other = SaveFile.load(self.output)
        other.level("k_2").set_text("k2", "CAMBIADO")
        checks = verify_build(self.input.read_bytes(), encode_save_bytes(other.to_xml()),
                              build.target_slot, build.expected)
        self.assertTrue(any(not c.ok and "OTRO" in c.text for c in checks))

    def test_refuses_non_empty_target_and_ambiguous_names(self):
        with self.assertRaises(ValueError):
            build_sample_import(self.input, "OTRO", "ORIGEN", self.output)
        dup = write_synthetic_save(self.tmp / "dup.dat", {"PRUEBA": TARGET, "ORIGEN": SOURCE})
        save = SaveFile.load(dup)
        save.add_level(save.level("k_0").element)
        dup.write_bytes(save.to_bytes())
        with self.assertRaises(ValueError):
            build_sample_import(dup, "PRUEBA", "ORIGEN", self.tmp / "x.dat")


class TestEvidence(SyntheticSave):

    def test_compare_objects_like_gd_rewrite(self):
        expected = objs(["1,216,2,165,3,105,6,90,32,0.75", "1,1,2,285,3,105"])
        # GD podría reordenar claves, añadir otras o escribir 105.0.
        found = objs(["1,1,2,285,3,105.0", "1,216,3,105,2,165,6,90,32,0.75,155,1"])
        comparisons, extra = compare_objects(expected, found)
        self.assertEqual(extra, [])
        first, second = comparisons
        self.assertEqual(first.added, {"155": "1"})
        self.assertFalse(first.order_same)
        self.assertFalse(first.identical_text)
        self.assertEqual(second.changed, {"3": ("105", "105.0")})

        comparisons, extra = compare_objects(expected, objs(["1,216,2,999,3,105"]))
        self.assertIsNone(comparisons[0].found)
        self.assertEqual(len(extra), 1)

    def test_matching_prefers_exact_text_with_duplicates(self):
        # Dos objetos en el mismo (ID, X, Y): no deben cruzarse.
        expected = objs(["1,1,2,15,3,15,57,3", "1,1,2,15,3,15,57,4"])
        found = objs(["1,1,2,15,3,15,57,4", "1,1,2,15,3,15,57,3"])
        comparisons, extra = compare_objects(expected, found)
        self.assertTrue(all(c.identical_text for c in comparisons))
        self.assertEqual(extra, [])
        # Sin texto idéntico, gana el candidato con más pares en común.
        found = objs(["1,1,2,15,3,15,57,9", "1,1,2,15,3,15,57,4,6,90"])
        comparisons, _ = compare_objects(expected[1:], found)
        self.assertEqual(comparisons[0].found.get("57"), "4")

    def test_numeric_normalization_is_equivalent(self):
        comparisons, _ = compare_objects(objs(["1,1,2,15,3,105"]), objs(["1,1,2,15,3,105.0"]))
        self.assertFalse(comparisons[0].same_properties)
        self.assertTrue(comparisons[0].equivalent)
        self.assertEqual(comparisons[0].normalized, {"3": ("105", "105.0")})
        comparisons, _ = compare_objects(objs(["1,1,2,15,3,105,22,4"]), objs(["1,1,2,15,3,105"]))
        self.assertFalse(comparisons[0].equivalent)

    def test_order_by_sections(self):
        # Esperado: columna 165 fila 1, columna 285 fila 1, columna 165 fila 2.
        expected = objs(["1,1,2,165,3,105", "1,1,2,285,3,105", "1,1,2,165,3,255"])
        self.assertEqual([o.index for o in section_order(expected)], [0, 2, 1])
        gd_like = objs(["1,1,2,165,3,105", "1,1,2,165,3,255", "1,1,2,285,3,105"])
        order = describe_order(compare_objects(expected, gd_like)[0])
        self.assertFalse(order["same"])
        self.assertTrue(order["sections"])
        other = objs(["1,1,2,285,3,105", "1,1,2,165,3,105", "1,1,2,165,3,255"])
        self.assertFalse(describe_order(compare_objects(expected, other)[0])["sections"])
        # Negativos: se trunca hacia cero (-15 y 15 en la misma sección).
        self.assertEqual([o.index for o in section_order(objs(["1,1,2,15,3,0", "1,1,2,-15,3,0"]))], [0, 1])

    def test_editor_diff_and_possible_matches(self):
        base = "kS38,1_40_6_1000|1_0_6_1001|,kA13,0"
        diff = diff_editor_data(base, "kS38,1_40_6_1000|1_0_6_1001|1_255_6_1004|,kA13,0,kA15,0")
        self.assertEqual(list(diff["channels"]["added"]), ["1004"])
        self.assertEqual(diff["added"], {"kA15": "0"})
        self.assertEqual(diff["changed"], {})
        comparisons, extra = compare_objects(objs(["1,216,2,165,3,105"]), objs(["1,216,2,999,3,105"]))
        self.assertEqual([(p, o.get("2")) for p, o in possible_matches(comparisons, extra)], [(0, "999")])
        self.assertIsNone(comparisons[0].found)

    def test_compare_evidence_end_to_end(self):
        build_sample_import(self.input, "PRUEBA", "ORIGEN", self.output)
        # Simula lo que GD escribiría: mismo contenido, k48 añadido.
        evidence = SaveFile.load(self.output)
        evidence.level("k_0").set_text("k48", str(len(evidence.level("k_0").content().objects)), tag="i")
        evidence_path = self.tmp / "after.dat"
        evidence_path.write_bytes(evidence.to_bytes())

        data = compare_evidence(self.output, evidence_path, "PRUEBA")
        self.assertTrue(all(c.identical_text for c in data["comparisons"]))
        self.assertTrue(data["order_same"])
        self.assertEqual(data["others"], [("ORIGEN", True), ("OTRO", True)])
        self.assertIn("k48", data["metadata_diff"])

    def test_cli_build_and_compare(self):
        report = self.tmp / "r.md"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = import_check.main(["build", "--input", str(self.input), "--target-level", "PRUEBA",
                                      "--source-level", "ORIGEN", "--output", str(self.output),
                                      "--report", str(report)])
        self.assertEqual(code, 0, out.getvalue())
        text = report.read_text(encoding="utf-8")
        self.assertIn("VÁLIDO", text)
        self.assertIn("control", text)
        self.assertTrue(Path(str(self.output) + ".sha256").read_text().startswith(sha256_file(self.output)))

        with contextlib.redirect_stdout(io.StringIO()):
            again = import_check.main(["build", "--input", str(self.input), "--target-level", "PRUEBA",
                                       "--source-level", "ORIGEN", "--output", str(self.output),
                                       "--report", str(report)])
        self.assertEqual(again, 1)  # no sobrescribe

        with contextlib.redirect_stdout(io.StringIO()):
            code = import_check.main(["compare", "--expected", str(self.output), "--evidence", str(self.output),
                                      "--target-level", "PRUEBA", "--report", str(self.tmp / "c.md")])
        self.assertEqual(code, 0)
        self.assertIn("idéntico", (self.tmp / "c.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
