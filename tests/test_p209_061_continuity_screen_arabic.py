"""The continuity screen in Arabic: the merge, both sides of a conflict, and what a choice says.

The screen was English end to end - the headline, the row for each merged record, the conflict
sentence naming both devices, the buttons, the place it says the person was, and the sentence after
settling one. These tests hold all of it to the sentence table, and hold the English screen to the
words it had.
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from unittest.mock import patch

from core import continuity

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_APP = None

HERE = continuity.Device("here", "This laptop")
THERE = continuity.Device("there", "The desktop")


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def states(here_revision=2, there_revision=3, agreed=1):
    local = continuity.State(HERE)
    remote = continuity.State(THERE)
    local.put(continuity.Record("session-1", here_revision, "wrote it here", 100))
    remote.put(continuity.Record("session-1", there_revision, "wrote it there", 200))
    local.agreed["session-1"] = agreed
    remote.agreed["session-1"] = agreed
    return local, remote


def screen_in(language, **kwargs):
    from gui.continuity_screen import ContinuityScreen

    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return ContinuityScreen(*states(**kwargs)), patcher


@NEEDS_QT
class TheContinuityScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.screen, patcher = screen_in("ar")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_conflict_is_said_in_arabic(self):
        line = self.screen.conflict_widgets[0]["label"].text()
        self.assertTrue(_ARABIC.search(line), line)

    def test_the_conflict_still_names_both_devices_and_both_versions(self):
        line = self.screen.conflict_widgets[0]["label"].text()
        self.assertIn("This laptop", line)
        self.assertIn("The desktop", line)
        self.assertIn("wrote it here", line)
        self.assertIn("wrote it there", line)

    def test_the_headline_says_how_many_are_left_in_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.headline.text()), self.screen.headline.text())

    def test_the_keep_buttons_are_arabic_and_name_their_device(self):
        pair = self.screen.conflict_widgets[0]["buttons"]
        for side in ("local", "remote"):
            text = pair[side].text()
            self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("THIS LAPTOP", pair["local"].text())

    def test_where_the_person_was_is_said_in_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.where_label.text()),
                        self.screen.where_label.text())

    def test_settling_one_is_said_in_arabic(self):
        conflict = self.screen.conflict_widgets[0]["conflict"]
        self.screen.settle(conflict, "local")
        said = self.screen.status.text()
        self.assertTrue(_ARABIC.search(said), said)
        self.assertNotIn("kept beside it", said)


@NEEDS_QT
class AnAgreeingArabicPair(unittest.TestCase):
    def test_nothing_to_settle_is_said_in_arabic(self):
        qt_app()
        from gui.continuity_screen import ContinuityScreen

        local = continuity.State(HERE)
        remote = continuity.State(THERE)
        local.put(continuity.Record("session-1", 1, "same", 100))
        remote.put(continuity.Record("session-1", 1, "same", 100))
        local.agreed["session-1"] = 1
        remote.agreed["session-1"] = 1
        with patch("core.i18n.current", lambda: "ar"):
            screen = ContinuityScreen(local, remote)
            try:
                said = screen.headline.text()
            finally:
                screen.close()
        self.assertTrue(_ARABIC.search(said), said)


@NEEDS_QT
class TheEnglishScreenIsUnchanged(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.screen, patcher = screen_in("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_conflict_sentence_is_the_one_it_had(self):
        line = self.screen.conflict_widgets[0]["label"].text()
        self.assertIn("both sides changed it", line)

    def test_the_keep_button_still_starts_with_keep(self):
        self.assertTrue(self.screen.conflict_widgets[0]["buttons"]["local"].text().startswith("KEEP"))

    def test_the_window_title_is_a_sentence_not_a_key(self):
        self.assertNotIn(".", self.screen.windowTitle())
        self.assertEqual(self.screen.windowTitle(), "Continue on another device")


if __name__ == "__main__":
    unittest.main()
