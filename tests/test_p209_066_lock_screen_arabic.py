"""The lock screen in Arabic: the badge, the buttons, the field and every word a screen reader says.

The lock screen is the first thing a person meets when the app is locked, and it was English end to
end - including the accessible names, which a blind person hears.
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
    from PyQt6.QtWidgets import QApplication, QWidget

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def a_lock(language):
    from gui.lock_screen import LockScreen

    qt_app()
    from PyQt6.QtWidgets import QWidget

    host = QWidget()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return LockScreen(host), host, patcher


@NEEDS_QT
class TheLockScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self.lock, self.host, patcher = a_lock("ar")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.host.close)

    def test_the_badge_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.lock._badge.text()), self.lock._badge.text())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.lock.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_field_hint_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.lock._key.placeholderText()))

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.lock.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])


@NEEDS_QT
class TheEnglishLockScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        self.lock, self.host, patcher = a_lock("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.host.close)
        self.assertIn("LOCKED", self.lock._badge.text())
        self.assertEqual(self.lock.accessibleName(), "BATMAN security lock screen")
        self.assertEqual(self.lock._key.accessibleName(), "Licence key")


if __name__ == "__main__":
    unittest.main()
