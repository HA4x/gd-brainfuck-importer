import base64
import gzip
import unittest
import zlib

from gd_brainfuck_importer.save_format import (
    COMPRESSION_GZIP,
    COMPRESSION_ZLIB,
    CONTAINER_PLAIN_XML,
    GD_XML_DECLARATION,
    UnsupportedSaveFormat,
    decode_save_bytes,
    encode_save_bytes,
)
from gd_brainfuck_importer.save_manager import encode_save_data, inspect_save_data
from tests.support import build_save_xml
from gd_brainfuck_importer.level_codec import LevelContent

XML = GD_XML_DECLARATION + b'<plist version="1.0" gjver="2.0"><dict /></plist>'


def xor(data: bytes) -> bytes:
    return bytes(b ^ 11 for b in data)


class TestSaveFormat(unittest.TestCase):

    def test_native_round_trip(self):
        encoded = encode_save_bytes(XML)
        decoded = decode_save_bytes(encoded)
        self.assertEqual(decoded.xml, XML)
        self.assertEqual(decoded.format.compression, COMPRESSION_GZIP)
        self.assertTrue(decoded.format.native)
        self.assertEqual(decoded.format.xml_declaration, GD_XML_DECLARATION)

    def test_encryption_is_xor_11_over_urlsafe_base64(self):
        encoded = encode_save_bytes(XML)
        compressed = base64.urlsafe_b64decode(xor(encoded))
        self.assertEqual(compressed[:2], b"\x1f\x8b")
        self.assertEqual(gzip.decompress(compressed), XML)

    def test_compat_wrapper(self):
        self.assertEqual(encode_save_data(XML), encode_save_bytes(XML))

    def test_unpadded_and_whitespace_are_accepted(self):
        encoded = encode_save_bytes(XML)
        unpadded = xor(xor(encoded).rstrip(b"="))
        self.assertEqual(decode_save_bytes(unpadded + b"\n").xml, XML)

    def test_zlib_is_read_but_not_native(self):
        data = xor(base64.urlsafe_b64encode(zlib.compress(XML)))
        decoded = decode_save_bytes(data)
        self.assertEqual(decoded.xml, XML)
        self.assertEqual(decoded.format.compression, COMPRESSION_ZLIB)
        self.assertFalse(decoded.format.native)

    def test_foreign_declaration_is_not_native(self):
        xml = b"<?xml version='1.0' encoding='utf-8'?>\n<plist />"
        decoded = decode_save_bytes(encode_save_bytes(xml))
        self.assertFalse(decoded.format.native)

    def test_plain_xml(self):
        decoded = decode_save_bytes(XML)
        self.assertEqual(decoded.format.container, CONTAINER_PLAIN_XML)
        self.assertFalse(decoded.format.native)

    def test_unsupported_formats(self):
        for data in (b"", b"\x00\x01\x02\xff" * 10, xor(base64.urlsafe_b64encode(b"no comprimido"))):
            with self.subTest(data=data[:10]):
                with self.assertRaises(UnsupportedSaveFormat):
                    decode_save_bytes(data)

    def test_inspect_counts_levels(self):
        xml = build_save_xml({
            "A": LevelContent("kS38,x", ""),
            "B": LevelContent("kS38,x", "1,1,2,15,3,15;"),
        })
        self.assertEqual(inspect_save_data(xml)["levels_found"], 2)


if __name__ == "__main__":
    unittest.main()
