"""The status board in Arabic: its own words, and the facts it shows, not only its title.

The screen's buttons were already Arabic and the body was still English, because the sentences it
shows come from the board's modules. These tests hold the screen to the whole of it: the summary,
the section names, the words for a section's state, the reason a section could not report, and the
names of the facts inside it. A module's own error message stays as it came - translating a
library's error would hide what failed.
"""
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


def sources():
    """Two sections that answer, one that fails, three nobody gave a source for."""
    return {
        "assistants": lambda: {"count": 2, "active": "Alfred"},
        "models": lambda: {"model": "llama3.2", "provider": "ollama", "url": "http://localhost:11434"},
        "resources": lambda: (_ for _ in ()).throw(RuntimeError("psutil is not installed")),
    }


def arabic_screen():
    from gui.status_screen import StatusScreen

    with patch("core.i18n.current", lambda: "ar"):
        return StatusScreen(sources)


@NEEDS_QT
class TheBoardSpeaksArabic(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.screen = arabic_screen()
        self.addCleanup(self.screen.close)
        self.body = self.screen._body.toPlainText()
        self.summary = self.screen._summary.text()

    def test_the_summary_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.summary), self.summary)

    def test_the_summary_keeps_the_numbers_the_board_reported(self):
        self.assertIn("2", self.summary)
        self.assertIn("6", self.summary)

    def test_a_section_is_named_in_arabic(self):
        self.assertIn("المساعدين", self.body)
        self.assertIn("الموديلات", self.body)

    def test_a_section_state_is_arabic(self):
        self.assertIn("مش معروف", self.body)
        self.assertIn("تمام", self.body)

    def test_the_reason_a_section_did_not_report_is_arabic(self):
        self.assertIn("مفيش مصدر للقسم ده", self.body)

    def test_a_fact_inside_a_section_is_named_in_arabic(self):
        self.assertIn("العدد: 2", self.body)

    def test_a_modules_own_error_stays_as_it_came(self):
        self.assertIn("RuntimeError: psutil is not installed", self.body)

    def test_the_close_button_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(any(_ARABIC.search(word) for word in words), words)


@NEEDS_QT
class TheEnglishBoardIsUnchanged(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.status_screen import StatusScreen

        with patch("core.i18n.current", lambda: "en"):
            self.screen = StatusScreen(sources)
        self.addCleanup(self.screen.close)

    def test_the_english_summary_still_counts_the_sections(self):
        self.assertIn("2 of 6 sections reported", self.screen._summary.text())

    def test_the_english_section_name_is_the_modules_name(self):
        self.assertIn("ASSISTANTS", self.screen._body.toPlainText())


if __name__ == "__main__":
    unittest.main()
