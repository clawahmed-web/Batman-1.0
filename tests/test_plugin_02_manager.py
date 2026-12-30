"""Developer Platform: install, switch on, take a permission back, take it out.

The manifest check says whether a plugin is safe to load. This says what happens to it
afterwards, and the rules that matter are the ones about not losing things:

- installing copies the plugin into the app's own folder, and it arrives switched off;
- a permission can be taken back without switching the plugin off and without touching
  its data;
- removing a plugin moves its files into old/ and leaves its data folder alone, so
  nothing is deleted;
- a dangerous permission needs a person to approve it, every time it is granted;
- a plugin that never asked for a permission cannot be given it;
- the registry survives a bad write and refuses to be read as something it is not.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import plugin_manager, plugin_sdk


class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.source = self.root / "source" / "weather_brief"
        self.source.mkdir(parents=True)
        (self.source / "plugin.py").write_text("TOOL = {}\n", encoding="utf-8")
        self.manifest = {
            "name": "weather_brief",
            "version": "1.0.0",
            "entry": "plugin.py",
            "description": "says the weather",
            "capabilities": ["read_files", "network"],
        }
        self.write_manifest()

    def write_manifest(self, **overrides):
        manifest = dict(self.manifest)
        manifest.update(overrides)
        (self.source / plugin_sdk.MANIFEST_NAME).write_text(
            json.dumps(manifest), encoding="utf-8")

    def install(self):
        return plugin_manager.install(self.state, self.source)

    # --- installing -------------------------------------------------------

    def test_install_copies_the_plugin_in_and_leaves_it_switched_off(self):
        entry = self.install()
        self.assertFalse(entry["enabled"])
        self.assertEqual(entry["granted"], [])
        copied = Path(entry["folder"])
        self.assertTrue((copied / "plugin.py").is_file())
        self.assertNotEqual(copied.parent.parent, self.source.parent)
        self.assertTrue(plugin_manager.data_folder(self.state, "weather_brief").is_dir())

    def test_install_refuses_a_second_copy_of_the_same_plugin(self):
        self.install()
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            self.install()
        self.assertIn("already installed", str(caught.exception))

    def test_install_refuses_a_plugin_whose_manifest_is_wrong(self):
        self.write_manifest(capabilities=["read_files", "become_admin"])
        with self.assertRaises(plugin_sdk.PluginError):
            self.install()
        self.assertEqual(plugin_manager.installed(self.state), [])

    # --- switching on and off --------------------------------------------

    def test_a_plugin_has_to_be_installed_and_present_before_it_can_be_switched_on(self):
        self.install()
        entry = plugin_manager.enable(self.state, "weather_brief")
        self.assertTrue(entry["enabled"])
        import shutil
        shutil.rmtree(Path(entry["folder"]))
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.enable(self.state, "weather_brief")
        self.assertIn("missing", str(caught.exception))

    def test_switching_off_keeps_the_files_and_the_permissions(self):
        entry = self.install()
        plugin_manager.grant(self.state, "weather_brief", "read_files")
        plugin_manager.enable(self.state, "weather_brief")
        off = plugin_manager.disable(self.state, "weather_brief")
        self.assertFalse(off["enabled"])
        self.assertEqual(off["granted"], ["read_files"])
        self.assertTrue(Path(entry["folder"]).is_dir())
        self.assertFalse(plugin_manager.may(self.state, "weather_brief", "read_files"))

    def test_switching_on_a_plugin_nobody_installed_is_refused(self):
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.enable(self.state, "weather_brief")
        self.assertIn("no plugin called", str(caught.exception))

    # --- permissions ------------------------------------------------------

    def test_a_permission_can_be_taken_back_without_losing_the_plugin_or_its_data(self):
        entry = self.install()
        plugin_manager.grant(self.state, "weather_brief", "read_files")
        plugin_manager.enable(self.state, "weather_brief")
        notes = plugin_manager.data_folder(self.state, "weather_brief") / "notes.txt"
        notes.write_text("what the plugin remembers", encoding="utf-8")
        after = plugin_manager.revoke(self.state, "weather_brief", "read_files")
        self.assertEqual(after["granted"], [])
        self.assertTrue(after["enabled"], "taking a permission back must not switch it off")
        self.assertTrue(Path(entry["folder"]).is_dir())
        self.assertEqual(notes.read_text(encoding="utf-8"), "what the plugin remembers")
        self.assertFalse(plugin_manager.may(self.state, "weather_brief", "read_files"))

    def test_a_plugin_cannot_be_granted_something_it_never_asked_for(self):
        self.install()
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.grant(self.state, "weather_brief", "delete_files")
        self.assertIn("never asked", str(caught.exception))

    def test_a_permission_outside_the_vocabulary_does_not_exist(self):
        self.install()
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.grant(self.state, "weather_brief", "become_admin")
        self.assertIn("not a capability", str(caught.exception))

    def test_a_dangerous_permission_needs_a_person_to_say_yes(self):
        self.write_manifest(capabilities=["read_files", "delete_files"], approval=True)
        self.install()
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.grant(self.state, "weather_brief", "delete_files")
        self.assertIn("approve", str(caught.exception))
        entry = plugin_manager.grant(self.state, "weather_brief", "delete_files", approved=True)
        self.assertIn("delete_files", entry["granted"])

    def test_revoking_something_not_granted_is_refused(self):
        self.install()
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.revoke(self.state, "weather_brief", "read_files")
        self.assertIn("does not have", str(caught.exception))

    # --- removal ----------------------------------------------------------

    def test_removing_moves_the_files_to_old_and_keeps_the_data(self):
        entry = self.install()
        notes = plugin_manager.data_folder(self.state, "weather_brief") / "notes.txt"
        notes.write_text("keep me", encoding="utf-8")
        gone = plugin_manager.remove(self.state, "weather_brief")
        self.assertFalse(Path(entry["folder"]).is_dir())
        self.assertIsNotNone(gone["moved_to"])
        self.assertTrue(Path(gone["moved_to"]).is_dir(), "the files have to still exist")
        self.assertTrue((Path(gone["moved_to"]) / "plugin.py").is_file())
        self.assertFalse(gone["enabled"])
        self.assertEqual(gone["granted"], [])
        self.assertEqual(notes.read_text(encoding="utf-8"), "keep me")
        self.assertFalse(plugin_manager.may(self.state, "weather_brief", "read_files"))

    def test_removing_twice_keeps_both_copies(self):
        self.install()
        first = plugin_manager.remove(self.state, "weather_brief")
        second = plugin_manager.remove(self.state, "weather_brief")
        self.assertTrue(Path(first["moved_to"]).is_dir())
        self.assertIsNone(second["moved_to"])
        kept = list((self.state / plugin_manager.OLD_FOLDER).iterdir())
        self.assertEqual(len(kept), 1)

    # --- the registry itself ---------------------------------------------

    def test_the_list_of_plugins_survives_being_read_again(self):
        self.install()
        plugin_manager.grant(self.state, "weather_brief", "network")
        again = plugin_manager.installed(self.state)
        self.assertEqual([entry["name"] for entry in again], ["weather_brief"])
        self.assertEqual(again[0]["granted"], ["network"])

    def test_a_broken_registry_is_reported_not_ignored(self):
        self.install()
        (self.state / plugin_manager.REGISTRY_NAME).write_text("{not json", encoding="utf-8")
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.installed(self.state)
        self.assertIn("cannot be read", str(caught.exception))

    def test_a_registry_shaped_wrong_is_reported_not_ignored(self):
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / plugin_manager.REGISTRY_NAME).write_text('{"plugins": []}', encoding="utf-8")
        with self.assertRaises(plugin_manager.PluginManagerError) as caught:
            plugin_manager.installed(self.state)
        self.assertIn("not shaped", str(caught.exception))

    def test_only_switched_on_plugins_are_active(self):
        self.install()
        self.assertEqual(plugin_manager.active(self.state), [])
        plugin_manager.enable(self.state, "weather_brief")
        self.assertEqual([entry["name"] for entry in plugin_manager.active(self.state)],
                         ["weather_brief"])


if __name__ == "__main__":
    unittest.main()
