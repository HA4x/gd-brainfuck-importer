import base64
import unittest
import xml.etree.ElementTree as ET

from gd_brainfuck_importer.level_codec import LevelContent, decode_k4_text
from gd_brainfuck_importer.save_file import SaveFile, SaveStructureError
from gd_brainfuck_importer.save_format import encode_save_bytes
from tests.support import build_save_xml, real_save_path

EMPTY = LevelContent("kS38,1_40", "", has_separator=True)
ONE = LevelContent("kS38,1_0", "1,1,2,15,3,15;")


def make_save(levels):
    return SaveFile.from_bytes(encode_save_bytes(build_save_xml(levels)))


class TestSaveFile(unittest.TestCase):

    def test_levels_and_metadata(self):
        save = make_save({"NUEVO": EMPTY, "VIEJO": ONE})
        levels = save.levels()
        self.assertEqual([e.slot for e in levels], ["k_0", "k_1"])
        self.assertEqual(save.names(), ["NUEVO", "VIEJO"])
        self.assertEqual(levels[1].content().objects, ["1,1,2,15,3,15"])
        self.assertTrue(save.format.native)
        self.assertEqual(save.game_version, "2")
        keys = [k for k, _, _ in levels[0].metadata()]
        self.assertIn("k2", keys)
        self.assertNotIn("k4", keys)

    def test_unmodified_round_trip_is_byte_identical(self):
        xml = build_save_xml({"A": EMPTY, "B": ONE})
        save = SaveFile.from_bytes(encode_save_bytes(xml))
        self.assertEqual(save.to_xml(), xml)

    def test_empty_level_keeps_trailing_separator(self):
        save = make_save({"A": EMPTY})
        entry = save.level("k_0")
        text_before = decode_k4_text(entry.raw_k4)
        entry.set_content(entry.content())
        self.assertEqual(decode_k4_text(entry.raw_k4), text_before)
        self.assertTrue(text_before.endswith(";"))

    def test_k4_is_padded_like_gd(self):
        save = make_save({"A": ONE})
        entry = save.level("k_0")
        entry.set_content(entry.content())
        self.assertEqual(len(entry.raw_k4) % 4, 0)

    def test_add_level_goes_to_k0_and_renumbers(self):
        save = make_save({"A": EMPTY, "B": ONE})
        other = make_save({"C": ONE}).level("k_0")
        new = save.add_level(other.element)
        self.assertEqual(new.slot, "k_0")
        self.assertEqual(save.names(), ["C", "A", "B"])
        self.assertEqual([e.slot for e in save.levels()], ["k_0", "k_1", "k_2"])
        # Es una copia: cambiarla no afecta al origen.
        new.set_text("k2", "CAMBIADO")
        self.assertEqual(other.name, "C")

    def test_replace_level_keeps_slot(self):
        save = make_save({"A": EMPTY, "B": ONE})
        other = make_save({"C": ONE}).level("k_0")
        save.replace_level("k_1", other.element)
        self.assertEqual(save.names(), ["A", "C"])

    def test_duplicate_names_by_slot(self):
        save = make_save({"A": EMPTY})
        save.add_level(save.level("k_0").element)
        self.assertEqual(len(save.find_by_name("A")), 2)

    def test_level_without_k4(self):
        save = make_save({"A": EMPTY})
        element = save.level("k_0").element
        children = list(element)
        for i, child in enumerate(children):
            if child.text == "k4":
                element.remove(children[i + 1])
                element.remove(child)
                break
        entry = save.level("k_0")
        self.assertFalse(entry.has_data)
        with self.assertRaises(ValueError):
            entry.content()
        with self.assertRaises(ValueError):
            entry.set_content(ONE)

    def test_description_base64(self):
        save = make_save({"A": EMPTY})
        entry = save.level("k_0")
        entry.set_text("k3", base64.urlsafe_b64encode("Hola GD".encode()).decode())
        self.assertEqual(entry.description, "Hola GD")

    def test_not_a_levels_file(self):
        xml = b'<?xml version="1.0"?><plist version="1.0" gjver="2.0"><dict><k>GS_value</k><d /></dict></plist>'
        with self.assertRaises(SaveStructureError):
            SaveFile.from_bytes(encode_save_bytes(xml))


class TestRealSaveRoundTrip(unittest.TestCase):
    """Opcional: con GD_SAVE_PATH, el XML sin cambios debe ser idéntico."""

    def test_real_save_xml_identical(self):
        path = real_save_path()
        if path is None:
            self.skipTest("Define GD_SAVE_PATH para probar con un guardado real")
        from gd_brainfuck_importer.save_format import decode_save_bytes

        raw = path.read_bytes()
        save = SaveFile.from_bytes(raw)
        if not save.format.native:
            self.skipTest("El guardado no está en formato nativo de GD")
        self.assertEqual(save.to_xml(), decode_save_bytes(raw).xml)


if __name__ == "__main__":
    unittest.main()
