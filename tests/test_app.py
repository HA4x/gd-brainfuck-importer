"""Prueba de humo de la interfaz. Se omite si no hay tkinter o pantalla."""

import os
import tempfile
import time
import unittest
from pathlib import Path

from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.safe_io import sha256_file
from gd_brainfuck_importer.save_file import SaveFile
from tests.support import write_synthetic_save

try:
    import tkinter  # noqa: F401
    from tkinter import filedialog, messagebox
    HAS_TK = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
except ImportError:
    HAS_TK = False

EXAMPLE_JSON = Path(__file__).resolve().parent.parent / "examples" / "gd-brainfuck-triggers.json"


@unittest.skipUnless(HAS_TK, "tkinter o pantalla no disponibles")
class TestAppSmoke(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.save = write_synthetic_save(self.tmp / "CCLocalLevels.dat", {
            "DESTINO": LevelContent("kS38,1_40", "", has_separator=True),
            "ORIGEN": LevelContent("kS38,1_0", "1,1268,2,15,3,15,51,7;1,1,2,45,3,15,57,7;"),
        })
        self.events = []
        self._patches = [
            (messagebox, "showinfo", lambda *a, **k: self.events.append(("info", a))),
            (messagebox, "showerror", lambda *a, **k: self.events.append(("error", a))),
            (messagebox, "askyesno", lambda *a, **k: True),
            (filedialog, "asksaveasfilename", lambda **k: str(self.tmp / "out.dat")),
        ]
        self._saved = [(obj, name, getattr(obj, name)) for obj, name, _ in self._patches]
        for obj, name, value in self._patches:
            setattr(obj, name, value)
        self.addCleanup(lambda: [setattr(o, n, v) for o, n, v in self._saved])

        from gd_brainfuck_importer.app import ImporterApp
        self.app = ImporterApp()
        self.addCleanup(self.app.destroy)

    def wait(self, condition, timeout=20):
        start = time.time()
        while not condition():
            self.app.update()
            time.sleep(0.01)
            self.assertLess(time.time() - start, timeout)

    def test_full_flow(self):
        app = self.app
        digest = sha256_file(self.save)
        app.open_target(self.save)
        self.wait(lambda: app.ws is not None and not app.busy)
        self.assertEqual(app.ws.save.names(), ["DESTINO", "ORIGEN"])

        # Objetos: el Spawn arrastra su dependencia (grupo 7).
        tab = app.tab_objects
        tab.source_level.set("k_1 · ORIGEN")
        tab.load_objects()
        self.wait(lambda: not app.busy)
        tab.tree.selection_set("0")
        tab.position.target.set("k_0 · DESTINO")
        tab.import_selection()
        self.assertEqual(len(app.ws.save.level("k_0").content().objects), 2)

        # Brainfuck (funciones heredadas incluidas).
        app.load_data(EXAMPLE_JSON.read_text(encoding="utf-8"))
        app.preview_conversion()
        self.assertTrue(app.converted_objects)

        app.tab_home.save_copy()
        self.wait(lambda: not app.busy)
        self.assertEqual(app.validated_copy, self.tmp / "out.dat")
        self.assertEqual(sha256_file(self.save), digest)
        self.assertEqual(len(SaveFile.load(self.tmp / "out.dat").level("k_0").content().objects), 2)
        self.assertFalse([e for e in self.events if e[0] == "error"])


if __name__ == "__main__":
    unittest.main()
