"""Pruebas de la interfaz. Se omiten si no hay tkinter o pantalla."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.safe_io import sha256_file
from gd_brainfuck_importer.save_file import SaveFile
from gd_brainfuck_importer.user_paths import APP_DIR_ENV
from tests.support import write_synthetic_save

try:
    import tkinter
    from tkinter import filedialog, messagebox
    HAS_TK = os.name == "nt" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if HAS_TK:
        tkinter.Tcl()
except (ImportError, RuntimeError):
    HAS_TK = False

EXAMPLE_JSON = Path(__file__).resolve().parent.parent / "examples" / "gd-brainfuck-triggers.json"


@unittest.skipUnless(HAS_TK, "tkinter o pantalla no disponibles")
class AppTestCase(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        # Carpeta de la aplicación (copias, ajustes) dentro del temporal.
        env = mock.patch.dict(os.environ, {APP_DIR_ENV: str(self.tmp / "home")})
        env.start()
        self.addCleanup(env.stop)
        self.save = write_synthetic_save(self.tmp / "CCLocalLevels.dat", {
            "DESTINO": LevelContent("kS38,1_40", "", has_separator=True),
            "ORIGEN": LevelContent("kS38,1_0", "1,1268,2,15,3,15,51,7;1,1,2,45,3,15,57,7;"),
        })
        self.events = []
        self.asked = []
        self._patches = [
            (messagebox, "showinfo", lambda *a, **k: self.events.append(("info", a))),
            (messagebox, "showwarning", lambda *a, **k: self.events.append(("warning", a))),
            (messagebox, "showerror", lambda *a, **k: self.events.append(("error", a))),
            (messagebox, "askyesno", lambda *a, **k: self.asked.append(a) or True),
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

    def errors(self):
        return [e for e in self.events if e[0] == "error"]


class TestAdvancedMode(AppTestCase):

    def test_full_flow(self):
        app = self.app
        digest = sha256_file(self.save)
        app.open_target(self.save)
        self.wait(lambda: app.ws is not None and not app.busy)
        self.wait(lambda: not app.simple.counting and not app.busy)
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
        self.assertTrue(app.tab_bf.objects)

        app.tab_home.save_copy()
        self.wait(lambda: not app.busy)
        self.assertEqual(app.validated_copy, self.tmp / "out.dat")
        self.assertEqual(sha256_file(self.save), digest)
        self.assertEqual(len(SaveFile.load(self.tmp / "out.dat").level("k_0").content().objects), 2)
        self.assertFalse(self.errors())


class TestShapes(AppTestCase):

    def open(self):
        app = self.app
        app.open_target(self.save)
        self.wait(lambda: app.ws is not None and not app.busy and not app.simple.counting)
        app.go("shapes")
        return app.shapes

    def test_available_in_simple_mode(self):
        self.assertFalse(self.app.advanced.get())
        view = self.open()
        self.assertEqual(self.app.page, "shapes")
        self.assertTrue(view.winfo_manager())
        self.assertFalse(view.place_box.winfo_manager())          # posición automática

    def test_add_and_undo(self):
        view = self.open()
        before = sha256_file(self.save)
        view.choose("platform")
        view.raw["platform"]["width"].set("3")
        view.raw["platform"]["spikes"].set("Encima")
        view.select_slot("k_1")
        self.assertTrue(view.canvas.find_all())                  # vista previa
        self.assertIn("en el suelo", view.where.cget("text"))
        with mock.patch("gd_brainfuck_importer.quick_import.gd_running", return_value=False):
            view.add()
            self.wait(lambda: not self.app.busy and not self.app.simple.counting)
            objects = SaveFile.load(self.save).level("k_1").content().objects
            self.assertEqual(len(objects), 2 + 6)
            self.assertIn("1,1,2,135,3,15", objects)               # detrás de lo que había (x ≤ 45) + 60
            self.assertIn("Deshacer", [w.cget("text") for w in view.result.winfo_children()])
            view.undo()
            self.wait(lambda: not self.app.busy and not self.app.simple.counting)
        self.assertEqual(sha256_file(self.save), before)
        self.assertFalse(self.errors())

    def test_refuses_with_gd_open_and_bad_values(self):
        view = self.open()
        before = sha256_file(self.save)
        view.select_slot("k_1")
        view.raw["sphere"]["count"].set("abc")
        self.assertIn("número", view.warning.cget("text"))
        self.assertIn("disabled", view.add_button.state())
        view.reset()
        with mock.patch("gd_brainfuck_importer.quick_import.gd_running", return_value=True):
            view.add()
        self.assertEqual(sha256_file(self.save), before)
        self.assertTrue(any(e[0] == "warning" for e in self.events))

    def test_advanced_shows_position(self):
        self.app.advanced.set(True)
        self.app.toggle_mode()
        view = self.open()
        self.assertTrue(view.place_box.winfo_manager())
        view.auto_place.set(False)
        view.pos_x.set("600")
        view.pos_y.set("90")
        view.select_slot("k_1")
        left, bottom, _r, _t = view.generated.bounds()
        self.assertGreaterEqual(left, 600)
        self.assertGreaterEqual(bottom, 90)


class TestSimpleMode(AppTestCase):

    def open(self):
        app = self.app
        app.open_target(self.save)
        self.wait(lambda: app.ws is not None and not app.busy and not app.simple.counting)
        return app.simple

    def test_starts_simple_and_remembers_advanced(self):
        app = self.app
        self.assertFalse(app.advanced.get())
        self.assertTrue(app.simple.winfo_manager())
        self.assertFalse(app.advanced_view.winfo_manager())
        self.assertIn("disabled", app.simple.import_button.state())

        app.advanced.set(True)
        app.toggle_mode()
        self.assertTrue(app.advanced_view.winfo_manager())
        self.assertFalse(app.simple.winfo_manager())
        from gd_brainfuck_importer.app import ImporterApp
        again = ImporterApp()
        self.addCleanup(again.destroy)
        self.assertTrue(again.advanced.get())

    def test_update_notice(self):
        from gd_brainfuck_importer.app import ImporterApp
        from gd_brainfuck_importer.updates import Release
        app = self.app
        self.assertFalse(app.update_box.winfo_manager())       # oculto por defecto
        opened = []
        with mock.patch("gd_brainfuck_importer.updates.check_for_update",
                        return_value=Release("99.0.0", "https://example.invalid/r", "v99")), \
                mock.patch("webbrowser.open", side_effect=opened.append):
            app.check_updates()
            self.wait(lambda: app.update_box.winfo_manager())
            self.assertIn("99.0.0", app.update_version.cget("text"))
            app.open_update()
        self.assertEqual(opened, ["https://example.invalid/r"])

        app.notify_updates.set(False)
        app.toggle_update_notice()
        self.assertFalse(app.update_box.winfo_manager())
        again = ImporterApp(check_updates=True)
        self.addCleanup(again.destroy)
        self.assertFalse(again.notify_updates.get())            # se recuerda

    def test_levels_marked_and_empty_one_preselected(self):
        simple = self.open()
        self.assertEqual(simple.level_counts, {"k_0": 0, "k_1": 2})
        self.assertEqual(simple.selected_slot(), "k_0")
        self.assertIn("vacío", simple.level.get())
        self.assertIn("2 objetos", [v for v in simple.level["values"] if "ORIGEN" in v][0])

    def test_bad_program_is_explained(self):
        simple = self.open()
        self.assertFalse(simple.set_program('{"no": "es un programa"}', "malo.json"))
        self.assertEqual(len(self.errors()), 1)
        self.assertIsNone(self.app.data)
        self.assertIn("disabled", simple.import_button.state())

    def test_import_backup_and_undo(self):
        simple = self.open()
        original = sha256_file(self.save)
        self.assertTrue(simple.set_program(EXAMPLE_JSON.read_text(encoding="utf-8"), "ejemplo.json"))
        self.assertNotIn("disabled", simple.import_button.state())

        with mock.patch("gd_brainfuck_importer.simple_view.gd_running", return_value=False):
            simple.do_import()
            self.wait(lambda: not self.app.busy and not simple.counting)
        self.assertFalse(self.errors(), self.events)
        self.assertIn("61 objetos", self.asked[-1][1])

        # El original se ha sustituido por la copia validada, con copia de seguridad.
        saved = SaveFile.load(self.save)
        self.assertEqual(len(saved.level("k_0").content().objects), 61)
        self.assertEqual(len(saved.level("k_1").content().objects), 2)
        self.assertEqual(sha256_file(simple.last_backup.path), original)
        self.assertTrue(list((self.tmp / "home" / "guardados validados").glob("*.dat")))
        self.assertIn("Listo", simple.result_text.get())
        self.assertEqual(simple.level_counts["k_0"], 61)   # recargado y recontado
        self.assertEqual(simple.selected_slot(), "k_0")
        self.assertIn("acabas de importar", simple.level_text.get())

        with mock.patch("gd_brainfuck_importer.simple_view.gd_running", return_value=False):
            simple.undo()
            self.wait(lambda: not self.app.busy and not simple.counting)
        self.assertEqual(sha256_file(self.save), original)
        self.assertIn("Deshecho", simple.result_text.get())
        self.assertIn("vacío", simple.level_text.get())
        self.assertFalse(self.errors(), self.events)

    def test_refuses_while_gd_is_open(self):
        simple = self.open()
        original = sha256_file(self.save)
        simple.set_program(EXAMPLE_JSON.read_text(encoding="utf-8"), "ejemplo.json")
        with mock.patch("gd_brainfuck_importer.simple_view.gd_running", return_value=True):
            simple.do_import()
        self.assertEqual([e[0] for e in self.events][-1], "warning")
        self.assertFalse(self.asked)
        self.assertEqual(sha256_file(self.save), original)

    def test_save_changed_on_disk_is_reloaded_not_overwritten(self):
        simple = self.open()
        simple.set_program(EXAMPLE_JSON.read_text(encoding="utf-8"), "ejemplo.json")
        write_synthetic_save(self.save, {"DESTINO": LevelContent("kS38,1_40", "", has_separator=True),
                                         "NUEVO": LevelContent("kS38,1_0", "1,1,2,15,3,15;")})
        changed = sha256_file(self.save)
        with mock.patch("gd_brainfuck_importer.simple_view.gd_running", return_value=False):
            simple.do_import()
            self.wait(lambda: not self.app.busy and not simple.counting)
        self.assertEqual(sha256_file(self.save), changed)
        self.assertEqual(self.app.ws.save.names(), ["DESTINO", "NUEVO"])
        self.assertFalse(self.asked)


if __name__ == "__main__":
    unittest.main()
