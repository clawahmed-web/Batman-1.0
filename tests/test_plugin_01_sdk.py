"""Developer Platform: a plugin manifest that says what the plugin may do.

The matrix asks for an SDK, plugin templates and documentation, and none of it
existed. The manifest is the part that decides whether a plugin is safe to load, so
that is what this holds - including the ways a manifest can lie.

- name, version, entry, description and capabilities are all required, and each has a
  shape that is checked;
- the entry has to sit inside the plugin's own folder, so a manifest cannot point at
  something else on the machine;
- a capability that is not in the shared vocabulary is refused, so a plugin cannot
  invent a permission;
- deleting files, running commands or sending messages needs "approval": true;
- scaffold writes a template that already validates, and refuses to write over a
  folder that already has something in it.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import plugin_sdk


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / "plugin"
        self.folder.mkdir()
        (self.folder / "plugin.py").write_text("TOOL = {}\n", encoding="utf-8")

    def write(self, **overrides):
        manifest = {
            "name": "weather_brief",
            "version": "1.0.0",
            "entry": "plugin.py",
            "description": "says the weather",
            "capabilities": ["read_files"],
        }
        manifest.update(overrides)
        (self.folder / plugin_sdk.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    def test_a_reasonable_manifest_passes(self):
        self.write()
        self.assertEqual(plugin_sdk.validate(self.folder)["name"], "weather_brief")

    def test_every_required_field_is_required(self):
        for field in plugin_sdk.REQUIRED:
            with self.subTest(field=field):
                manifest = {
                    "name": "weather_brief", "version": "1.0.0", "entry": "plugin.py",
                    "description": "d", "capabilities": ["read_files"],
                }
                manifest.pop(field)
                (self.folder / plugin_sdk.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaises(plugin_sdk.PluginError) as raised:
                    plugin_sdk.validate(self.folder)
                self.assertIn(field, str(raised.exception))

    def test_the_name_and_version_have_a_shape(self):
        self.write(name="Weather Brief")
        with self.assertRaises(plugin_sdk.PluginError):
            plugin_sdk.validate(self.folder)
        self.write(name="weather_brief", version="1.0")
        with self.assertRaises(plugin_sdk.PluginError):
            plugin_sdk.validate(self.folder)

    def test_an_entry_outside_the_plugin_folder_is_refused(self):
        (Path(self.temp.name) / "outside.py").write_text("x = 1\n", encoding="utf-8")
        self.write(entry="../outside.py")
        with self.assertRaises(plugin_sdk.PluginError) as raised:
            plugin_sdk.validate(self.folder)
        self.assertIn("outside the plugin folder", str(raised.exception))

    def test_an_entry_that_does_not_exist_is_refused(self):
        self.write(entry="missing.py")
        with self.assertRaises(plugin_sdk.PluginError) as raised:
            plugin_sdk.validate(self.folder)
        self.assertIn("does not exist", str(raised.exception))

    def test_a_capability_that_does_not_exist_is_refused(self):
        self.write(capabilities=["read_files", "read_minds"])
        with self.assertRaises(plugin_sdk.PluginError) as raised:
            plugin_sdk.validate(self.folder)
        self.assertIn("read_minds", str(raised.exception))

    def test_a_plugin_has_to_declare_something(self):
        self.write(capabilities=[])
        with self.assertRaises(plugin_sdk.PluginError):
            plugin_sdk.validate(self.folder)

    def test_a_dangerous_capability_needs_approval(self):
        self.write(capabilities=["delete_files"])
        with self.assertRaises(plugin_sdk.PluginError) as raised:
            plugin_sdk.validate(self.folder)
        self.assertIn("approval", str(raised.exception))
        self.write(capabilities=["delete_files"], approval=True)
        self.assertEqual(plugin_sdk.validate(self.folder)["approval"], True)

    def test_a_folder_without_a_manifest_is_refused(self):
        manifest = self.folder / plugin_sdk.MANIFEST_NAME
        if manifest.exists():
            manifest.unlink()
        with self.assertRaises(plugin_sdk.PluginError) as raised:
            plugin_sdk.validate(self.folder)
        self.assertIn("no plugin.json", str(raised.exception))


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / "new_plugin"

    def test_a_template_is_written_and_already_valid(self):
        manifest = plugin_sdk.scaffold(self.folder, name="new_plugin", description="does a thing")
        self.assertEqual(manifest["name"], "new_plugin")
        for name in (plugin_sdk.MANIFEST_NAME, plugin_sdk.TEMPLATE_ENTRY, "README.md"):
            self.assertTrue((self.folder / name).is_file(), name)
        self.assertEqual(plugin_sdk.validate(self.folder)["name"], "new_plugin")

    def test_a_dangerous_template_sets_approval_itself(self):
        plugin_sdk.scaffold(self.folder, name="cleaner", description="tidies",
                            capabilities_wanted=("read_files", "delete_files"))
        self.assertTrue(plugin_sdk.validate(self.folder)["approval"])

    def test_nothing_is_written_over(self):
        plugin_sdk.scaffold(self.folder, name="new_plugin", description="does a thing")
        with self.assertRaises(plugin_sdk.PluginError) as raised:
            plugin_sdk.scaffold(self.folder, name="new_plugin", description="again")
        self.assertIn("refusing to write over", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
