"""An assistant can be made from the screen, and it says when it will be there.

The registry has held the same seven assistants since it was written. This screen adds one: an id,
a name people see, and the character it speaks in, saved into the same registry the app reads at
start-up.

The rules the registry already had are the rules the screen keeps - a name that is taken is refused
case-insensitively, an id that is not a slug is refused, nothing is written when the input is wrong -
and one more of its own: it says the new assistant appears at the next start, because the running
window built its list when it opened.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import assistant_profiles

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; new-assistant installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication([])
    return _APP


@NEEDS_QT
class MakingAnAssistant(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.assistant_new_screen import NewAssistantScreen
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "batman_profiles.json"
        assistant_profiles.save_profiles(self.path, assistant_profiles.defaults())
        self.screen = NewAssistantScreen(registry_path=self.path)

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def test_the_screen_lists_the_assistants_that_are_already_there(self):
        self.assertEqual(len(self.screen.assistants()), len(assistant_profiles.defaults()))
        self.assertTrue(any("ALFRED" in line for line in self.screen.assistants()))

    def test_creating_one_writes_it_to_the_registry(self):
        result = self.screen.create("oracle", "ORACLE", "Calm analyst who answers in short lines.")

        self.assertTrue(result["ok"], result)
        saved = assistant_profiles.load_profiles(self.path)
        self.assertIn("oracle", saved)
        self.assertEqual(saved["oracle"].display_name, "ORACLE")
        self.assertEqual(len(self.screen.assistants()), len(assistant_profiles.defaults()) + 1)

    def test_the_screen_says_the_new_assistant_appears_at_the_next_start(self):
        self.screen.create("oracle", "ORACLE", "Calm analyst.")
        self.assertIn("next start", self.screen.detail())

    def test_a_display_name_that_is_taken_is_refused_case_insensitively(self):
        before = self.path.read_bytes()

        result = self.screen.create("alfred2", "alfred", "Another butler.")

        self.assertFalse(result["ok"])
        self.assertIn("already in use", result["error"])
        self.assertEqual(self.path.read_bytes(), before, "a refused name still wrote the registry")

    def test_an_id_that_is_not_a_slug_is_refused_and_writes_nothing(self):
        before = self.path.read_bytes()

        result = self.screen.create("Not A Slug!", "SOMETHING", "whatever")

        self.assertFalse(result["ok"])
        self.assertIn("Not created", self.screen.detail())
        self.assertEqual(self.path.read_bytes(), before)

    def test_an_id_that_already_exists_is_refused(self):
        result = self.screen.create("alfred", "ALFRED THE SECOND", "A second butler.")

        self.assertFalse(result["ok"])
        self.assertIn("already there", result["error"])

    def test_an_empty_character_is_refused(self):
        result = self.screen.create("ghost", "GHOST", "   ")

        self.assertFalse(result["ok"])
        self.assertNotIn("ghost", assistant_profiles.load_profiles(self.path))


if __name__ == "__main__":
    unittest.main()
