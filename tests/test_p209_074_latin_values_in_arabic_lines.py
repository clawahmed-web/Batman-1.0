"""A Latin value inside an Arabic line stays one piece.

A path, a field name, a mesh name or a MAC address dropped into an Arabic sentence drags the words
around it: the separator after it jumps to the end of the line and the sentence reads backwards. The
four screens that mix the two now go through one rule, `gui.bidi.isolate`, so the fix cannot drift
apart from screen to screen.
"""
from __future__ import annotations

import importlib.util
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

LRI, PDI = "\u2066", "\u2069"
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


class TheRuleItself(unittest.TestCase):
    def test_an_arabic_line_keeps_the_value_as_one_piece(self):
        from gui.bidi import isolate

        with patch("core.i18n.current", lambda: "ar"):
            self.assertEqual(isolate("/tmp/notes.txt"), f"{LRI}/tmp/notes.txt{PDI}")

    def test_an_english_line_is_left_alone(self):
        from gui.bidi import isolate

        with patch("core.i18n.current", lambda: "en"):
            self.assertEqual(isolate("/tmp/notes.txt"), "/tmp/notes.txt")

    def test_a_whole_mapping_at_once(self):
        from gui.bidi import isolate_all

        with patch("core.i18n.current", lambda: "ar"):
            self.assertEqual(isolate_all({"field": "prompt", "line": 7}),
                             {"field": f"{LRI}prompt{PDI}", "line": f"{LRI}7{PDI}"})

    def test_nothing_in_gives_nothing_out(self):
        from gui.bidi import isolate_all

        self.assertEqual(isolate_all(None), {})


@NEEDS_QT
class TheScreensUseTheOneRule(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def keep(self, widget):
        self._kept.append(widget)
        return widget

    def test_the_log_check_reason_isolates_the_field_name(self):
        from gui.log_check_screen import LogCheckScreen

        qt_app()
        with patch("core.i18n.current", lambda: "ar"):
            screen = self.keep(LogCheckScreen())
            why = screen._why({"line": 2, "why": "prompt was written in the clear",
                               "why_key": "log_guard.in_the_clear",
                               "why_values": {"field": "prompt"}})
        self.assertIn(f"{LRI}prompt{PDI}", why, why)

    def test_the_avatar_reason_isolates_the_mesh_name(self):
        from gui.avatar_check_screen import AvatarCheckScreen

        qt_app()
        with patch("core.i18n.current", lambda: "ar"):
            screen = self.keep(AvatarCheckScreen())
            with patch("core.avatar_export.check_avatar_detailed",
                       lambda data: [{"key": "avatar.mesh_no_positions",
                                      "values": {"mesh": "mira"},
                                      "text": "the mesh mira has no positions"}]):
                with patch("pathlib.Path.read_bytes", lambda self: b"x"):
                    screen.check("whatever.glb")
        detail = screen.detail()
        self.assertIn(f"{LRI}mira{PDI}", detail, detail)

    def test_the_wake_route_isolates_the_mac_and_the_host(self):
        from gui.wake_screen import WakeScreen

        qt_app()
        with patch("core.i18n.current", lambda: "ar"):
            screen = self.keep(WakeScreen(config={"wake_mac": "aa:bb:cc:dd:ee:ff",
                                                  "wake_host": "192.168.1.20", "wake_port": 9}))
            route = screen._route.text()
        self.assertIn(f"{LRI}AA:BB:CC:DD:EE:FF{PDI}", route, route)
        self.assertIn(f"{LRI}192.168.1.20{PDI}", route, route)

    def test_the_permissions_answer_isolates_the_path(self):
        from gui.permissions_screen import PermissionsScreen

        class Store:
            def list_grants(self):
                return [{"profile": "work", "resource_type": "file", "operation": "read",
                         "resource_id": "/tmp/notes.txt"}]

            def revoke(self, *args):
                return True

        qt_app()
        with patch("core.i18n.current", lambda: "ar"):
            screen = self.keep(PermissionsScreen(manager=Store()))
            screen._list.setCurrentRow(0)
            screen.revoke_selected()
            detail = screen.detail()
        self.assertIn(f"{LRI}/tmp/notes.txt{PDI}", detail, detail)

    def test_nothing_is_isolated_in_english(self):
        from gui.wake_screen import WakeScreen

        qt_app()
        with patch("core.i18n.current", lambda: "en"):
            screen = self.keep(WakeScreen(config={"wake_mac": "aa:bb:cc:dd:ee:ff",
                                                  "wake_host": "192.168.1.20", "wake_port": 9}))
            route = screen._route.text()
        self.assertNotIn(LRI, route, route)
        self.assertIn("AA:BB:CC:DD:EE:FF", route)


if __name__ == "__main__":
    unittest.main()
