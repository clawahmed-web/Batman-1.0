"""The cost-and-privacy screen in Arabic: the title, what it says about the model, and its buttons."""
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


def a_screen(language, model="llama3.2"):
    from gui.cost_screen import CostScreen

    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return CostScreen(base_url="http://localhost:11434", model=model), patcher


@NEEDS_QT
class TheCostScreenSpeaksArabic(unittest.TestCase):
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

    def test_the_no_prices_sentence_is_arabic(self):
        said = self.screen._prices.text()
        self.assertTrue(_ARABIC.search(said), said)

    def test_the_model_line_is_arabic_and_names_the_model(self):
        from PyQt6.QtWidgets import QLabel

        words = " | ".join(label.text() for label in self.screen.findChildren(QLabel))
        self.assertIn("llama3.2", words)
        self.assertTrue(_ARABIC.search(words), words)

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        buttons = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(buttons)
        for word in buttons:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")


@NEEDS_QT
class TheEnglishCostScreenIsUnchanged(unittest.TestCase):
    def test_it_reads_left_to_right_and_keeps_its_words(self):
        from PyQt6.QtCore import Qt

        qt_app()
        screen, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        try:
            self.assertEqual(screen.layoutDirection(), Qt.LayoutDirection.LeftToRight)
            self.assertEqual(screen.windowTitle(), "Cost and privacy")
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
