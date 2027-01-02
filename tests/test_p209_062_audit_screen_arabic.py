"""The private-mode trail screen in Arabic: its title, its buttons and what it says it read."""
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


def trail_with(*rows) -> Path:
    folder = Path(tempfile.mkdtemp())
    path = folder / "adult_mode_audit.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    return path


def a_trail():
    return trail_with({"ts": 1767000000.0, "event": "unlock"},
                      {"ts": 1767000100.0, "event": "lock"})


@NEEDS_QT
class TheTrailScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        qt_app()
        patcher = patch("core.i18n.current", lambda: "ar")
        patcher.start()
        self.addCleanup(patcher.stop)
        from gui.audit_screen import AuditScreen

        self.screen = AuditScreen(trail_path=a_trail())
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

    def test_the_count_is_arabic_and_keeps_the_number(self):
        said = self.screen._count.text()
        self.assertTrue(_ARABIC.search(said), said)
        self.assertIn("2", said)

    def test_a_clean_trail_is_said_in_arabic(self):
        said = self.screen._problems.text()
        self.assertTrue(_ARABIC.search(said), said)


@NEEDS_QT
class AnEmptyTrailInArabic(unittest.TestCase):
    def test_nothing_recorded_is_said_in_arabic(self):
        qt_app()
        with patch("core.i18n.current", lambda: "ar"):
            from gui.audit_screen import AuditScreen

            screen = AuditScreen(trail_path=Path(tempfile.mkdtemp()) / "nothing.jsonl")
            try:
                said = screen._count.text()
            finally:
                screen.close()
        self.assertTrue(_ARABIC.search(said), said)


@NEEDS_QT
class TheEnglishTrailIsUnchanged(unittest.TestCase):
    def test_the_english_screen_still_reads_left_to_right(self):
        from PyQt6.QtCore import Qt

        qt_app()
        from gui.audit_screen import AuditScreen

        screen = AuditScreen(trail_path=a_trail())
        try:
            self.assertEqual(screen.layoutDirection(), Qt.LayoutDirection.LeftToRight)
        finally:
            screen.close()

    def test_the_english_title_is_the_one_it_had(self):
        qt_app()
        from gui.audit_screen import AuditScreen

        screen = AuditScreen(trail_path=a_trail())
        try:
            self.assertEqual(screen.windowTitle(), "Private mode — what was recorded")
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
