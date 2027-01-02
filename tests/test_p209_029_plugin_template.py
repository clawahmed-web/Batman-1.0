"""Making a plugin from the screen produces a plugin the app can actually load.

core.plugin_sdk could write a template that already validates, and the plugin admin screen could
install a folder, and there was no way to get from one to the other without hand-writing a manifest
in a text editor. The button closes that: it writes the template, installs it switched off, and says
where the folder is.

The tests hold the part that matters - what comes out is a real plugin, not a folder that looks like
one - and the rule the project keeps: nothing is ever written over. A second try at the same name is
refused, and the first plugin's manifest is byte-for-byte what it was.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import plugin_manager, plugin_sdk

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; plugin-admin installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


# The screen is a QDialog, so these skip where Qt is not installed; the template itself is
# checked without Qt in TheTemplateItself below, which runs everywhere.
@NEEDS_QT
class MakingATemplate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name) / "state"
        self.where = Path(self.tmp.name) / "where"
        self.where.mkdir()
        qt_app()
        from gui.plugin_admin_screen import PluginAdminScreen
        self.screen = PluginAdminScreen(state_dir=self.state)

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def test_the_template_is_a_plugin_the_manager_lists_switched_off(self):
        result = self.screen.new_template(self.where, "weather_tool")

        self.assertTrue(result["ok"], result)
        installed = {entry["name"]: entry for entry in plugin_manager.installed(self.state)}
        self.assertIn("weather_tool", installed)
        self.assertFalse(installed["weather_tool"]["enabled"],
                         "a plugin started running because a file was created")

    def test_the_folder_it_writes_passes_validation_on_its_own(self):
        self.screen.new_template(self.where, "weather_tool")
        folder = self.where / "weather_tool"

        manifest = plugin_sdk.validate(folder)
        self.assertEqual(manifest["name"], "weather_tool")
        self.assertEqual((folder / plugin_sdk.MANIFEST_NAME).is_file(), True)
        self.assertTrue((folder / plugin_sdk.TEMPLATE_ENTRY).is_file())
        self.assertTrue((folder / "README.md").is_file())

    def test_a_second_try_at_the_same_name_is_refused_and_changes_nothing(self):
        self.screen.new_template(self.where, "weather_tool")
        manifest_path = self.where / "weather_tool" / plugin_sdk.MANIFEST_NAME
        before = manifest_path.read_bytes()

        result = self.screen.new_template(self.where, "weather_tool")

        self.assertFalse(result["ok"])
        self.assertIn("already has something in it", result["error"])
        self.assertEqual(manifest_path.read_bytes(), before, "the refusal still wrote over the plugin")

    def test_a_name_that_is_not_a_plugin_name_is_refused_with_the_reason(self):
        result = self.screen.new_template(self.where, "Not A Name!")

        self.assertFalse(result["ok"])
        self.assertIn("name", result["error"].lower())
        self.assertEqual(list(self.where.iterdir()), [], "a refused name still created a folder")

    def test_the_refusal_reaches_the_screen_and_the_plugin_list_does_not_grow(self):
        self.screen.new_template(self.where, "Bad Name!")
        text = self.screen._log.toPlainText()
        self.assertTrue(text, "the screen said nothing about the refusal")
        self.assertNotIn("Bad Name!", [e["name"] for e in plugin_manager.installed(self.state)])


class TheButtonIsThere(unittest.TestCase):
    @NEEDS_QT
    def test_the_screen_has_a_button_that_says_what_it_makes(self):
        qt_app()
        from PyQt6.QtWidgets import QPushButton

        from gui.plugin_admin_screen import PluginAdminScreen

        with tempfile.TemporaryDirectory() as folder:
            screen = PluginAdminScreen(state_dir=Path(folder))
            names = [b.accessibleName() for b in screen.findChildren(QPushButton)]
            screen.close()

        self.assertIn("Create a plugin template", names)


class TheTemplateItself(unittest.TestCase):
    def test_scaffold_refuses_a_folder_that_already_holds_something(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "taken"
            target.mkdir()
            (target / "notes.txt").write_text("mine", encoding="utf-8")
            with self.assertRaises(plugin_sdk.PluginError):
                plugin_sdk.scaffold(target, name="taken", description="x")
            self.assertEqual((target / "notes.txt").read_text(encoding="utf-8"), "mine")

    def test_the_manifest_it_writes_is_json_a_reader_can_check(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "reader"
            plugin_sdk.scaffold(target, name="reader", description="reads things")
            body = json.loads((target / plugin_sdk.MANIFEST_NAME).read_text(encoding="utf-8"))
            self.assertEqual(body["name"], "reader")
            self.assertEqual(body["description"], "reads things")
            self.assertIn("version", body)


if __name__ == "__main__":
    unittest.main()
