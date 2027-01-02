"""Waking the computer reaches a screen, and the screen never claims the computer woke.

core.cloud could send a magic packet and nothing in the app could ask it to. This suite holds the
two things that make the screen worth having: pressing it really calls the send with the saved
config, and a send that works is reported as a send — never as a computer that is up, because a
magic packet is never answered.

The send is injected, so no test opens a socket or resolves a name.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import cloud

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; wake-on-lan-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


class ThePacket(unittest.TestCase):
    def test_a_magic_packet_is_six_ff_and_the_mac_sixteen_times(self):
        packet = cloud.magic_packet("aa:bb:cc:dd:ee:ff")
        self.assertEqual(len(packet), 102)
        self.assertEqual(packet[:6], b"\xff" * 6)
        self.assertEqual(packet[6:], bytes.fromhex("aabbccddeeff") * 16)

    def test_every_way_of_writing_a_mac_is_the_same_packet(self):
        for written in ("aa:bb:cc:dd:ee:ff", "AA-BB-CC-DD-EE-FF", "aabb.ccdd.eeff", "aabbccddeeff"):
            self.assertEqual(cloud.magic_packet(written), cloud.magic_packet("AA:BB:CC:DD:EE:FF"))

    def test_something_that_is_not_a_mac_is_refused_with_a_reason(self):
        for bad in ("", "aa:bb:cc", "zz:bb:cc:dd:ee:ff", "hello"):
            with self.assertRaises(ValueError) as caught:
                cloud.normalise_mac(bad)
            self.assertIn("MAC", str(caught.exception))


class WhatIsSetUp(unittest.TestCase):
    def test_a_url_or_a_mac_with_an_address_counts_as_configured(self):
        self.assertTrue(cloud.wake_configured({"wake_url": "https://wake.example/abc"}))
        self.assertTrue(cloud.wake_configured({"wake_mac": "aabbccddeeff", "wake_host": "home.example"}))

    def test_a_mac_without_an_address_or_nothing_at_all_is_not_configured(self):
        self.assertFalse(cloud.wake_configured({}))
        self.assertFalse(cloud.wake_configured({"wake_mac": "aabbccddeeff"}))
        self.assertFalse(cloud.wake_configured({"wake_host": "home.example"}))


class TheScreenSaysTheRoute(unittest.TestCase):
    @NEEDS_QT
    def test_the_mac_route_shows_the_normalised_mac_the_host_and_the_port(self):
        qt_app()
        from gui.wake_screen import WakeScreen

        screen = WakeScreen(config={"wake_mac": "aabbccddeeff", "wake_host": "home.example",
                                    "wake_port": 9})
        line = screen.route_line(screen.settings())
        self.assertIn("AA:BB:CC:DD:EE:FF", line)
        self.assertIn("home.example", line)
        self.assertIn("UDP 9", line)

    @NEEDS_QT
    def test_a_url_route_never_prints_the_url_because_it_can_carry_a_token(self):
        qt_app()
        from gui.wake_screen import WakeScreen

        screen = WakeScreen(config={"wake_url": "https://wake.example/secret-token-123"})
        line = screen.route_line(screen.settings())
        self.assertIn("wake URL", line)
        self.assertNotIn("secret-token-123", line)

    @NEEDS_QT
    def test_nothing_set_up_says_what_is_missing_instead_of_a_dead_button(self):
        qt_app()
        from gui.wake_screen import WakeScreen

        screen = WakeScreen(config={})
        line = screen.route_line(screen.settings())
        self.assertIn("not set up", line)
        self.assertIn("CLOUD AGENT", line)
        self.assertTrue(screen._wake.isEnabled(), "a disabled button would explain nothing")


class PressingIt(unittest.TestCase):
    @NEEDS_QT
    def test_pressing_calls_the_send_with_the_saved_config_and_shows_what_it_answered(self):
        qt_app()
        from gui.wake_screen import WakeScreen

        seen = []

        def sender(cfg):
            seen.append(cfg)
            return "wake.sent_mac", {"host": "home.example", "ports": "9"}

        cfg = {"wake_mac": "aabbccddeeff", "wake_host": "home.example"}
        screen = WakeScreen(config=cfg, sender=sender)
        text = screen.wake()

        self.assertEqual(seen, [cfg], "the send did not get the saved config")
        self.assertIn("magic packet sent", text)
        self.assertEqual(screen._result.text(), text)

    @NEEDS_QT
    def test_a_send_that_works_is_never_reported_as_a_computer_that_woke(self):
        qt_app()
        from gui.wake_screen import WakeScreen

        screen = WakeScreen(config={"wake_mac": "aabbccddeeff", "wake_host": "home.example"},
                            sender=lambda cfg: ("wake.sent_mac", {"host": "home.example", "ports": "9"}))
        text = screen.wake().lower()
        for claim in ("the computer is up", "woke", "is awake", "is on"):
            self.assertNotIn(claim, text)
        self.assertIn("sent", text)
        self.assertIn("checking in", screen._caveat.text().lower())

    @NEEDS_QT
    def test_a_refusal_is_shown_as_a_refusal_and_nothing_is_sent(self):
        qt_app()
        from gui.wake_screen import WakeScreen

        calls = []

        def sender(cfg):
            calls.append(cfg)
            raise RuntimeError("waking the computer is not set up")

        screen = WakeScreen(config={}, sender=sender)
        text = screen.wake()
        self.assertTrue(text.startswith("Not sent:"), text)
        self.assertIn("not set up", text)
        self.assertEqual(len(calls), 1, "the screen did not even try, so the reason is invented")


if __name__ == "__main__":
    unittest.main()
