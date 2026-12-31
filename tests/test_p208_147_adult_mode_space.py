"""The private space screen: it shows the state, the cast, the sessions, the memories, and where
the data goes - and while the mode is locked it shows the lock and nothing else.

The screen is wiring, so the tests hold the wiring: the lists are the ones the caller passed, the
data direction says what the caller said, the buttons call what they were given, and a locked
screen lists nothing.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication

from core import adult_mode
from gui.adult_mode_space import AdultModeSpace

PASSWORD = "correct horse battery"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class SpaceScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def unlock(self):
        adult_mode.activate(PASSWORD, confirm_adult=True)

    def screen(self, **kwargs):
        values = {"characters": ["Mira", "Sam"], "worlds": ["The Harbour"],
                  "sessions": ["the night", "the morning"],
                  "memories": [{"scope": "canon", "text": "the harbour closed"},
                               {"scope": "inference", "text": "he is afraid of water"}]}
        values.update(kwargs)
        widget = AdultModeSpace(**values)
        self.addCleanup(widget.deleteLater)
        return widget

    def test_a_locked_mode_shows_the_lock_and_no_lists(self):
        widget = self.screen()
        self.assertEqual(widget.lists(), {})
        self.assertEqual(widget.state(), "")
        self.assertIsNotNone(widget._lock_label)
        self.assertIn("locked", widget._lock_label.text().lower())

    def test_an_open_mode_shows_the_state(self):
        self.unlock()
        widget = self.screen()
        self.assertTrue(widget.state())

    def test_the_cast_and_the_worlds_are_the_ones_given(self):
        self.unlock()
        widget = self.screen()
        self.assertEqual(widget.lists()["characters"], ["Mira", "Sam"])
        self.assertEqual(widget.lists()["worlds"], ["The Harbour"])

    def test_the_sessions_of_this_space_are_listed(self):
        self.unlock()
        widget = self.screen()
        self.assertEqual(widget.lists()["sessions"], ["the night", "the morning"])

    def test_every_memory_is_shown_with_its_scope(self):
        self.unlock()
        widget = self.screen()
        rows = widget.lists()["memories"]
        self.assertEqual(len(rows), 2)
        self.assertIn("canon", rows[0])
        self.assertIn("inference", rows[1])

    def test_where_the_data_goes_is_said(self):
        self.unlock()
        self.assertIn("machine", self.screen(local=True).direction())
        self.assertIn("leaves", self.screen(local=False).direction())

    def test_the_lock_button_calls_what_it_was_given(self):
        self.unlock()
        called = []
        widget = self.screen(on_lock=lambda: called.append("lock"))
        widget._buttons[0].click()
        self.assertEqual(called, ["lock"])

    def test_the_leave_button_calls_what_it_was_given(self):
        self.unlock()
        called = []
        widget = self.screen(on_leave=lambda: called.append("leave"))
        widget._buttons[1].click()
        self.assertEqual(called, ["leave"])

    def test_a_button_with_nothing_wired_does_nothing(self):
        self.unlock()
        widget = self.screen()
        widget._buttons[0].click()
        widget._buttons[1].click()


if __name__ == "__main__":
    unittest.main()
