"""The marketplace reads a catalogue, refuses what it cannot trust, and copies nothing else."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core import marketplace, plugin_sdk


def write_plugin(folder: Path, name="note_taker", version="1.0.0", capabilities=("read_files",),
                 approval=False, entry="plugin.py", body="def run(parameters):\n    return 'ok'\n"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.json").write_text(json.dumps({
        "name": name, "version": version, "entry": entry,
        "description": "Takes notes and keeps them.",
        "capabilities": list(capabilities), "approval": approval}), encoding="utf-8")
    (folder / entry).write_text(body, encoding="utf-8")
    return folder


class TheCatalogueIsData(unittest.TestCase):
    def setUp(self):
        self.place = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.place, ignore_errors=True))

    def catalogue(self, automations):
        path = self.place / marketplace.CATALOGUE_NAME
        path.write_text(json.dumps({"automations": automations}), encoding="utf-8")
        return marketplace.load(path)

    def test_a_missing_catalogue_says_so_and_offers_nothing(self):
        loaded = marketplace.load(self.place / "nothing.json")
        self.assertEqual(loaded["entries"], [])
        self.assertIn("no catalogue", loaded["problems"][0])

    def test_a_broken_entry_is_reported_and_does_not_hide_the_others(self):
        write_plugin(self.place / "good")
        loaded = self.catalogue([
            {"name": "good", "version": "1.0.0", "description": "Works",
             "capabilities": ["read_files"], "source": "good"},
            {"name": "broken", "version": "1.0.0"},
        ])
        names = [entry["name"] for entry in loaded["entries"]]
        self.assertEqual(names, ["good", "broken"])
        self.assertEqual(loaded["problems"], ["broken: the entry is missing: description, capabilities, source"])
        self.assertEqual(marketplace.state_of(loaded["entries"][1], self.place / "plugins"), "problem")

    def test_the_same_name_twice_is_a_problem_not_two_entries(self):
        write_plugin(self.place / "one")
        loaded = self.catalogue([
            {"name": "one", "version": "1.0.0", "description": "a", "capabilities": ["read_files"],
             "source": "one"},
            {"name": "one", "version": "1.1.0", "description": "b", "capabilities": ["read_files"],
             "source": "one"},
        ])
        self.assertTrue(any("twice" in problem for problem in loaded["problems"]))

    def test_a_link_entry_says_it_is_a_link_and_installs_nothing(self):
        loaded = self.catalogue([{"name": "remote", "version": "1.0.0", "description": "From a link",
                                  "capabilities": ["read_files"], "source": "https://example.invalid/x.zip"}])
        entry = loaded["entries"][0]
        self.assertEqual(entry["kind"], "link")
        with self.assertRaises(marketplace.MarketplaceError) as caught:
            marketplace.install(entry, self.place / "plugins")
        self.assertIn("link", str(caught.exception))

    def test_search_keeps_the_entries_that_hold_every_word(self):
        write_plugin(self.place / "a", name="note_taker")
        write_plugin(self.place / "b", name="file_cleaner")
        loaded = self.catalogue([
            {"name": "note_taker", "version": "1.0.0", "description": "Takes notes",
             "capabilities": ["read_files"], "source": "a"},
            {"name": "file_cleaner", "version": "1.0.0", "description": "Cleans files",
             "capabilities": ["read_files"], "source": "b"},
        ])
        self.assertEqual([entry["name"] for entry in marketplace.search(loaded, "notes")], ["note_taker"])
        self.assertEqual([entry["name"] for entry in marketplace.search(loaded, "")], ["note_taker", "file_cleaner"])


class InstallingIsCheckedFirst(unittest.TestCase):
    def setUp(self):
        import shutil
        self.place = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.place, ignore_errors=True))
        self.plugins = self.place / "plugins"

    def entry_for(self, folder, **overrides):
        measured = marketplace.digest(folder)
        entry = {"name": "note_taker", "version": "1.0.0", "description": "Takes notes",
                 "capabilities": ["read_files"], "source": str(folder), "kind": "folder",
                 "path": str(folder), "digest": measured, "problem": ""}
        entry.update(overrides)
        return entry

    def test_a_valid_folder_is_copied_and_what_it_asks_for_is_reported(self):
        folder = write_plugin(self.place / "source")
        answer = marketplace.install(self.entry_for(folder), self.plugins)
        self.assertEqual(answer["name"], "note_taker")
        self.assertTrue((self.plugins / "note_taker" / "plugin.json").is_file())
        self.assertEqual(answer["capabilities"], ["read_files"])
        self.assertFalse(answer["approval"])

    def test_installing_twice_is_refused_and_the_first_copy_is_kept(self):
        folder = write_plugin(self.place / "source")
        marketplace.install(self.entry_for(folder), self.plugins)
        with self.assertRaises(marketplace.MarketplaceError) as caught:
            marketplace.install(self.entry_for(folder), self.plugins)
        self.assertIn("already installed", str(caught.exception))
        self.assertTrue((self.plugins / "note_taker" / "plugin.json").is_file())

    def test_a_folder_that_does_not_match_its_digest_is_refused(self):
        folder = write_plugin(self.place / "source")
        entry = self.entry_for(folder, digest="0" * 64)
        with self.assertRaises(marketplace.MarketplaceError) as caught:
            marketplace.install(entry, self.plugins)
        self.assertIn("digest", str(caught.exception))
        self.assertFalse((self.plugins / "note_taker").exists())

    def test_a_folder_that_calls_itself_something_else_is_refused(self):
        folder = write_plugin(self.place / "source", name="other_plugin")
        with self.assertRaises(marketplace.MarketplaceError) as caught:
            marketplace.install(self.entry_for(folder), self.plugins)
        self.assertIn("other_plugin", str(caught.exception))

    def test_a_plugin_the_loader_refuses_is_not_copied(self):
        folder = write_plugin(self.place / "source", capabilities=("delete_everything",))
        with self.assertRaises(plugin_sdk.PluginError):
            marketplace.install(self.entry_for(folder), self.plugins)
        self.assertFalse((self.plugins / "note_taker").exists())

    def test_a_dangerous_capability_needs_the_manifest_to_say_approval(self):
        folder = write_plugin(self.place / "source", capabilities=("run_commands",), approval=False)
        with self.assertRaises(plugin_sdk.PluginError) as caught:
            marketplace.install(self.entry_for(folder), self.plugins)
        self.assertIn("approval", str(caught.exception))

    def test_the_digest_is_measured_from_the_files(self):
        folder = write_plugin(self.place / "source")
        before = marketplace.digest(folder)
        (folder / "plugin.py").write_text("def run(parameters):\n    return 'changed'\n", encoding="utf-8")
        self.assertNotEqual(marketplace.digest(folder), before)


class TheScreenSaysWhereEachEntryStands(unittest.TestCase):
    def setUp(self):
        import shutil
        self.place = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.place, ignore_errors=True))
        self.plugins = self.place / "plugins"
        write_plugin(self.place / "here")
        write_plugin(self.place / "there", name="file_cleaner")
        self.catalogue = self.place / marketplace.CATALOGUE_NAME
        self.catalogue.write_text(json.dumps({"automations": [
            {"name": "note_taker", "version": "1.0.0", "description": "Takes notes",
             "capabilities": ["read_files"], "source": "here"},
            {"name": "file_cleaner", "version": "1.0.0", "description": "Cleans files",
             "capabilities": ["read_files"], "source": "there"},
            {"name": "remote", "version": "1.0.0", "description": "From a link",
             "capabilities": ["read_files"], "source": "https://example.invalid/x.zip"},
            {"name": "broken", "version": "1.0.0"},
        ]}), encoding="utf-8")

    def test_every_entry_gets_one_state(self):
        marketplace.install(marketplace.load(self.catalogue)["entries"][0], self.plugins)
        page = marketplace.screen(marketplace.load(self.catalogue), self.plugins)
        states = {row["name"]: row["state"] for row in page["rows"]}
        self.assertEqual(states, {"note_taker": "installed", "file_cleaner": "available",
                                  "remote": "link", "broken": "problem"})
        self.assertTrue(page["problems"])

    def test_the_installed_list_is_read_from_the_folder(self):
        page = marketplace.screen(marketplace.load(self.catalogue), self.plugins)
        self.assertEqual(page["installed"], [])
        marketplace.install(marketplace.load(self.catalogue)["entries"][0], self.plugins)
        page = marketplace.screen(marketplace.load(self.catalogue), self.plugins)
        self.assertEqual([item["name"] for item in page["installed"]], ["note_taker"])


if __name__ == "__main__":
    unittest.main()
