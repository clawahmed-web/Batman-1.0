"""The wake screen in Arabic: the title, the button, the caveat, the route and every word heard.

The screen exists so a person can check what pressing the button would send, and then read what it
answered. It was English end to end, including the sentence under the button and the accessible
names, which a blind person hears instead of seeing the words.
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

_MAC = {"wake_mac": "aa:bb:cc:dd:ee:ff", "wake_host": "192.168.1.20", "wake_port": 9}
_URL = {"wake_url": "https://wake.example.test/poke"}


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def a_wake_screen(language, config=None, sender=None):
    from gui.wake_screen import WakeScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return WakeScreen(config=config if config is not None else {}, sender=sender), patcher


@NEEDS_QT
class TheWakeScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_wake_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_caveat_under_the_button_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._caveat.text()), self.screen._caveat.text())

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])

    def test_the_button_description_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._wake.accessibleDescription()))

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheWakeScreenSaysItsOwnSentencesInArabic(unittest.TestCase):
    def screen(self, config, sender=None):
        screen, patcher = a_wake_screen("ar", config=config, sender=sender)
        self.addCleanup(patcher.stop)
        # Qt deletes the widgets as soon as the Python wrapper goes, so keep it alive for the test.
        self._kept = getattr(self, "_kept", [])
        self._kept.append(screen)
        return screen

    def test_the_unset_route_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen({})._route.text()), self.screen({})._route.text())

    def test_the_mac_route_is_arabic_and_still_names_the_mac(self):
        text = self.screen(_MAC)._route.text()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("AA:BB:CC:DD:EE:FF", text)
        self.assertIn("192.168.1.20", text)

    def test_the_url_route_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen(_URL)._route.text()))

    def test_what_the_send_answered_is_arabic(self):
        screen = self.screen(_MAC, sender=lambda cfg: "packet away")
        text = screen.wake()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("packet away", text)

    def test_a_refusal_is_arabic(self):
        def refuse(cfg):
            raise OSError("no route to host")

        screen = self.screen(_MAC, sender=refuse)
        text = screen.wake()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("no route to host", text)


@NEEDS_QT
class TheEnglishWakeScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_wake_screen("en", config=_MAC)
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "WAKE THE COMPUTER")
        self.assertEqual(screen._wake.text(), "WAKE IT")
        self.assertTrue(screen._caveat.text().startswith("A magic packet is never answered"))
        self.assertEqual(screen._route.accessibleName(), "How this machine would be woken")
        self.assertTrue(screen._route.text().startswith("Route: magic packet to AA:BB:CC:DD:EE:FF"),
                        screen._route.text())


if __name__ == "__main__":
    unittest.main()
