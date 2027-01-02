"""The update screen in Arabic: what it says before a check, after one, and what a plan reads like."""
from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def a_screen(language):
    from gui.update_screen import UpdateScreen

    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return UpdateScreen(target=Path(tempfile.mkdtemp())), patcher


@NEEDS_QT
class TheUpdateScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.screen, patcher = a_screen("ar")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_screen_reads_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_a_folder_that_is_not_a_bundle_is_refused_in_arabic(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "nothing.txt").write_text("x", encoding="utf-8")
        self.screen.check(folder)
        said = self.screen.verdict()
        self.assertTrue(_ARABIC.search(said), said)
        self.assertNotIn("Refused", said)

    def test_the_plan_reads_in_arabic(self):
        plan = {"component": "model", "from_version": "1.0", "to_version": "2.0",
                "added": ["models/b.gguf"], "replaced": ["models/a.gguf"],
                "unchanged": [], "absent": []}
        said = self.screen.describe(plan)
        self.assertTrue(_ARABIC.search(said), said)
        self.assertIn("models/a.gguf", said)
        self.assertNotIn("Nothing has been applied", said)


@NEEDS_QT
class TheEnglishUpdateScreenIsUnchanged(unittest.TestCase):
    def test_it_reads_left_to_right_and_keeps_its_words(self):
        from PyQt6.QtCore import Qt

        qt_app()
        screen, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        try:
            self.assertEqual(screen.layoutDirection(), Qt.LayoutDirection.LeftToRight)
            self.assertEqual(screen.windowTitle(), "CHECK AN UPDATE")
            plan = {"component": "model", "from_version": "1.0", "to_version": "2.0",
                    "added": [], "replaced": [], "unchanged": [], "absent": []}
            self.assertIn("Nothing has been applied", screen.describe(plan))
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
