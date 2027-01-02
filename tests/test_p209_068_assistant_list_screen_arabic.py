"""The assistant list in Arabic: its title, its explanation, its panels and its button."""
from __future__ import annotations

import importlib.util
import re
import unittest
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
    from gui.assistant_list_screen import AssistantListScreen

    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return AssistantListScreen(), patcher


@NEEDS_QT
class TheAssistantListSpeaksArabic(unittest.TestCase):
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

    def test_the_button_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        left = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(left, [])


@NEEDS_QT
class TheEnglishAssistantListIsUnchanged(unittest.TestCase):
    def test_it_reads_left_to_right_and_keeps_its_words(self):
        from PyQt6.QtCore import Qt

        qt_app()
        screen, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        try:
            self.assertEqual(screen.layoutDirection(), Qt.LayoutDirection.LeftToRight)
            self.assertEqual(screen.windowTitle(), "ASSISTANTS")
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
