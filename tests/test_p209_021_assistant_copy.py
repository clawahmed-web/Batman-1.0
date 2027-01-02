"""Copying settings between assistants: settle every difference by name, overwrite nothing silently.

core.assistant_control could copy settings and stop at a conflict; nothing built the mapping it
works on, so the whole thing had no path in the app. This suite holds the mapping and the screen
that joins them - and the rule that a key the two assistants disagree about is a question, not a
silent overwrite.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import assistant_control, assistant_settings

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; assistant-copy-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


SETTINGS = {"alfred": {"voice": "Charon"}, "jarvis": {"voice": "Puck"}, "edith": {"voice": "Kore"}}


class MappingTests(unittest.TestCase):
    """The mapping the copy works on, with no Qt involved."""

    def test_a_snapshot_carries_every_assistant_and_the_keys_a_copy_touches(self):
        rows = assistant_settings.snapshot()
        self.assertTrue(rows)
        for values in rows.values():
            self.assertEqual(sorted(values), sorted(assistant_settings.KEYS))

    def test_two_assistants_that_disagree_are_a_conflict(self):
        self.assertEqual(assistant_settings.conflicts(SETTINGS, "alfred", "jarvis"), ["voice"])

    def test_two_assistants_that_agree_have_no_conflict(self):
        same = {"a": {"voice": "Puck"}, "b": {"voice": "Puck"}}
        self.assertEqual(assistant_settings.conflicts(same, "a", "b"), [])

    def test_a_copy_with_a_conflict_is_refused_until_it_is_settled(self):
        rows = {key: dict(value) for key, value in SETTINGS.items()}
        with self.assertRaises(assistant_control.ControlError):
            assistant_control.copy_settings(rows, "alfred", "jarvis")
        assistant_control.resolve_conflict(rows, "alfred", "jarvis", "voice", "source")
        done = assistant_control.copy_settings(rows, "alfred", "jarvis")
        self.assertEqual(done["copied"], ["voice"])
        self.assertEqual(rows["jarvis"]["voice"], "Charon")

    def test_settling_the_other_way_keeps_the_target(self):
        rows = {key: dict(value) for key, value in SETTINGS.items()}
        assistant_control.resolve_conflict(rows, "alfred", "jarvis", "voice", "target")
        self.assertEqual(rows["jarvis"]["voice"], "Puck")

    def test_applying_writes_through_the_store_and_says_which_keys_it_wrote(self):
        written = []
        result = assistant_settings.apply(SETTINGS, "jarvis",
                                         writer=lambda pid, voice: written.append((pid, voice)))
        self.assertEqual(result["written"], ["voice"])
        self.assertEqual(written, [("jarvis", "Puck")])


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    """The screen shows the difference and does not copy until it is settled."""

    def screen(self):
        from gui.assistant_copy_screen import AssistantCopyScreen

        qt_app()
        return AssistantCopyScreen(settings={key: dict(value) for key, value in SETTINGS.items()})

    def test_the_screen_lists_the_keys_a_copy_touches(self):
        screen = self.screen()
        try:
            self.assertIn("voice", screen._keys.text())
        finally:
            screen.close()

    def test_a_difference_is_shown_and_the_copy_is_refused_until_it_is_settled(self):
        screen = self.screen()
        try:
            screen._source.setCurrentIndex(0)
            screen._target.setCurrentIndex(1)
            self.assertEqual(screen.refresh()["conflicts"], 1)
            refused = screen.copy()
            self.assertFalse(refused["ok"])
            self.assertIn("overwritten", screen._result.text())
            screen.settle("alfred", "jarvis", "voice", "source")
            done = screen.copy()
            self.assertTrue(done["ok"])
            self.assertIn("voice", done["copied"])
        finally:
            screen.close()

    def test_the_same_assistant_twice_is_said_instead_of_copied(self):
        screen = self.screen()
        try:
            screen._source.setCurrentIndex(0)
            screen._target.setCurrentIndex(0)
            screen.refresh()
            self.assertFalse(screen.copy()["ok"])
            self.assertIn("different", screen._result.text())
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
