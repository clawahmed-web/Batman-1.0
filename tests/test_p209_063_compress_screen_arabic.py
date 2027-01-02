"""The compress screen in Arabic: the headline, the buttons, and what it says after a fold."""
from __future__ import annotations

import importlib.util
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


def conversation(count):
    return [{"role": "user" if index % 2 == 0 else "assistant",
             "content": f"line {index} of the conversation"} for index in range(count)]


def a_screen(language, count=25):
    from gui.compress_screen import CompressScreen

    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    screen = CompressScreen(messages=conversation(count),
                            archive_path=Path(tempfile.mkdtemp()) / "archive.json")
    return screen, patcher


@NEEDS_QT
class TheCompressScreenSpeaksArabic(unittest.TestCase):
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

    def test_the_headline_is_arabic_and_keeps_the_numbers(self):
        said = self.screen._headline.text()
        self.assertTrue(_ARABIC.search(said), said)
        self.assertIn("25", said)

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")


@NEEDS_QT
class AShortConversationInArabic(unittest.TestCase):
    def test_nothing_to_fold_is_said_in_arabic(self):
        qt_app()
        screen, patcher = a_screen("ar", count=3)
        self.addCleanup(patcher.stop)
        try:
            said = screen._headline.text()
        finally:
            screen.close()
        self.assertTrue(_ARABIC.search(said), said)


@NEEDS_QT
class TheEnglishCompressScreenIsUnchanged(unittest.TestCase):
    def test_the_screen_reads_left_to_right_and_speaks_english(self):
        from PyQt6.QtCore import Qt

        qt_app()
        screen, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        try:
            self.assertEqual(screen.layoutDirection(), Qt.LayoutDirection.LeftToRight)
            self.assertEqual(screen.windowTitle(), "Compress this conversation")
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
