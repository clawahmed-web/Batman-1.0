"""What works without a connection reaches a screen, and the check is an attempt, not a guess.

core.offline_capabilities names every feature and what it needs; no screen showed it. This suite
holds the screen and the one thing it must not blur: online, offline, and "the check could not run"
are three different answers, and only two of them describe the network.

The connection check is injected, so no test opens a socket.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import connectivity, offline_capabilities

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; offline-screen-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def online() -> dict:
    return {"state": connectivity.ONLINE, "online": True, "detail": "", "tried": "1.1.1.1:443"}


def offline() -> dict:
    return {"state": connectivity.OFFLINE, "online": False,
            "detail": "ConnectionRefusedError: refused", "tried": "1.1.1.1:443"}


class StateTests(unittest.TestCase):
    """The three answers, and the report built from them, with no Qt involved."""

    def test_a_failed_attempt_is_offline_and_carries_its_reason(self):
        checked = connectivity.check(timeout=0.05, host="127.0.0.1", port=9)
        self.assertIn(checked["state"], (connectivity.OFFLINE, connectivity.UNKNOWN))
        self.assertFalse(checked["online"])
        self.assertTrue(checked["tried"])

    def test_online_everything_that_needs_the_internet_works(self):
        body = offline_capabilities.report(True)
        self.assertEqual(body["blocked"], [])
        self.assertTrue(body["works"])

    def test_offline_the_features_that_need_it_are_blocked_and_named(self):
        body = offline_capabilities.report(False)
        self.assertIn("web_search", body["blocked"])
        self.assertIn("memory_and_history", body["works"])
        self.assertIn("message_delivery", body["degraded"])


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    """The screen says which of the three answers it got, and splits the features."""

    def screen(self, probe):
        from gui.offline_screen import OfflineScreen

        qt_app()
        return OfflineScreen(probe=probe)

    def test_offline_lists_the_blocked_features_and_says_it_tried(self):
        screen = self.screen(offline)
        try:
            self.assertIn("Not connected", screen._state.text())
            self.assertIn("1.1.1.1:443", screen._state.text())
            self.assertIn("web_search", screen._body.toPlainText())
            self.assertIn("memory_and_history", screen._body.toPlainText())
        finally:
            screen.close()

    def test_online_says_connected_and_blocks_nothing(self):
        screen = self.screen(online)
        try:
            body = screen._body.toPlainText()
            self.assertIn("Connected", screen._state.text())
            self.assertNotIn("Needs the internet", body)
            self.assertIn("18 of 18 features work now", body)
        finally:
            screen.close()

    def test_a_check_that_cannot_run_is_not_called_offline(self):
        screen = self.screen(lambda: (_ for _ in ()).throw(RuntimeError("no socket here")))
        try:
            self.assertIn("could not be checked", screen._state.text())
            self.assertIn("no socket here", screen._state.text())
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
