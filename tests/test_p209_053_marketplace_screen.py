"""The marketplace screen shows one state per entry and installs only what it can."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from core import marketplace, plugin_sdk

try:
    from PyQt6.QtWidgets import QApplication
except ModuleNotFoundError as exc:  # a runner without Qt skips instead of failing
    raise unittest.SkipTest("PyQt6 is not installed here") from exc

from gui.marketplace_screen import MarketplaceScreen, STATE_WORDS

app = QApplication.instance() or QApplication(["batman-tests"])


def write_plugin(folder: Path, name="note_taker", capabilities=("read_files",)):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "entry": "plugin.py",
        "description": "Takes notes and keeps them.",
        "capabilities": list(capabilities)}), encoding="utf-8")
    (folder / "plugin.py").write_text("def run(parameters):\n    return 'ok'\n", encoding="utf-8")
    return folder


class TheScreenReadsTheCatalogue(unittest.TestCase):
    def setUp(self):
        self.place = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.place, ignore_errors=True))
        self.plugins = self.place / "plugins"
        write_plugin(self.place / "here")
        self.catalogue = self.place / "marketplace.json"
        self.catalogue.write_text(json.dumps({"automations": [
            {"name": "note_taker", "version": "1.0.0", "description": "Takes notes",
             "capabilities": ["read_files"], "source": "here"},
            {"name": "remote", "version": "1.0.0", "description": "From a link",
             "capabilities": ["read_files"], "source": "https://example.invalid/x.zip"},
            {"name": "broken", "version": "1.0.0"},
        ]}), encoding="utf-8")
        self.screen = MarketplaceScreen(catalogue=self.catalogue, plugins_dir=self.plugins)
        self.addCleanup(self.screen.close)

    def test_every_entry_is_drawn_with_its_state(self):
        states = {row["name"]: row["state"] for row in self.screen.rows}
        self.assertEqual(states, {"note_taker": "available", "remote": "link", "broken": "problem"})
        self.assertIn(STATE_WORDS["link"], self.screen.rows[1]["label"].text())

    def test_a_link_entry_gets_no_install_button(self):
        by_name = {row["name"]: row for row in self.screen.rows}
        self.assertIsNone(by_name["remote"]["button"])
        self.assertIsNone(by_name["broken"]["button"])
        self.assertIsNotNone(by_name["note_taker"]["button"])

    def test_the_catalogue_problems_are_named_not_hidden(self):
        self.assertIn("broken", self.screen.problems_label.text())

    def test_installing_from_the_screen_copies_the_folder_and_says_where(self):
        answer = self.screen.install("note_taker")
        self.assertTrue(answer["installed"])
        self.assertTrue((self.plugins / "note_taker" / "plugin.json").is_file())
        self.assertIn("installed", self.screen.status.text())
        states = {row["name"]: row["state"] for row in self.screen.rows}
        self.assertEqual(states["note_taker"], "installed")

    def test_a_plugin_the_loader_refuses_is_not_installed_and_the_reason_is_shown(self):
        write_plugin(self.place / "danger", name="danger", capabilities=("run_commands",))
        body = json.loads(self.catalogue.read_text(encoding="utf-8"))
        body["automations"].append({"name": "danger", "version": "1.0.0",
                                    "description": "Runs commands", "capabilities": ["run_commands"],
                                    "source": "danger"})
        self.catalogue.write_text(json.dumps(body), encoding="utf-8")
        self.screen.refresh()
        answer = self.screen.install("danger")
        self.assertFalse(answer["installed"])
        self.assertIn("approval", answer["reason"])
        self.assertIn("not installed", self.screen.status.text())
        self.assertFalse((self.plugins / "danger").exists())

    def test_search_narrows_the_rows(self):
        self.screen.search.setText("notes")
        self.assertEqual([row["name"] for row in self.screen.rows], ["note_taker"])


if __name__ == "__main__":
    unittest.main()
