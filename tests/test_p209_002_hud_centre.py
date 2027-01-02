"""The three fixes Ahmed asked for on 31 Dec, each one tested where it can be.

1. Picking the centre already showing must not be a dead press.
2. A face that cannot be built must say why, not quietly draw the reactor.
3. The corner window must wear the interface's colours, so the accent reaches it too.
"""
from __future__ import annotations

import importlib.util
import unittest
from unittest import mock

from core import hud_centre

# The suite that runs on a bare runner has no Qt: the GUI half of the project is skipped there (165
# tests around this file are), and installing Qt into that step once took the runner down mid-suite.
# hud-centre-01 installs Qt and runs these for real on both systems.
HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; hud-centre-01 installs it")


class NextStyleTests(unittest.TestCase):
    def test_picking_a_different_centre_shows_it(self):
        self.assertEqual(hud_centre.next_style("face", "deck"), "face")
        self.assertEqual(hud_centre.next_style("deck", "core"), "deck")

    def test_picking_the_centre_already_showing_moves_on(self):
        self.assertEqual(hud_centre.next_style("face", "face"), "deck")
        self.assertEqual(hud_centre.next_style("deck", "deck"), "core")
        self.assertEqual(hud_centre.next_style("core", "core"), "face")

    def test_every_press_lands_somewhere_different(self):
        for style in hud_centre.STYLES:
            with self.subTest(style=style):
                self.assertNotEqual(hud_centre.next_style(style, style), style)

    def test_an_unknown_request_keeps_what_is_showing(self):
        self.assertEqual(hud_centre.next_style("hologram", "core"), "core")

    def test_an_unknown_current_falls_back_to_the_first_style(self):
        self.assertEqual(hud_centre.next_style("nonsense", "nonsense"), "deck")

    def test_labels_are_the_words_on_screen(self):
        self.assertEqual(hud_centre.label("face"), "FACE")
        self.assertEqual(hud_centre.label("core"), "REACTOR")
        self.assertEqual(hud_centre.label("deck"), "ARC CORE")


@NEEDS_QT
class SilentFailureTests(unittest.TestCase):
    """The HUD says why FACE cannot be drawn instead of pretending it drew it."""

    def hud(self):
        from PyQt6.QtWidgets import QApplication
        from gui.hud import HudCanvas as HUD

        app = QApplication.instance() or QApplication(['batman-tests'])
        return HUD("face.png")

    def test_a_working_face_has_nothing_to_report(self):
        hud = self.hud()
        hud.hud_style = "face"
        if hud._avatar is None:
            self.skipTest("this machine has no face renderer, so the other case is the one to test")
        self.assertEqual(hud.centre_notice(), "")

    def test_a_missing_face_reports_why_in_words(self):
        hud = self.hud()
        hud.hud_style = "face"
        hud._avatar = None
        hud.avatar_error = "RuntimeError: no glyph cache"
        notice = hud.centre_notice()
        self.assertIn("FACE is not available", notice)
        self.assertIn("no glyph cache", notice)

    def test_the_notice_is_only_about_the_face(self):
        hud = self.hud()
        hud.hud_style = "deck"
        hud._avatar = None
        self.assertEqual(hud.centre_notice(), "")

    def test_a_failed_constructor_is_remembered_not_swallowed(self):
        import gui.hud as hud_module

        class Broken:
            def __init__(self):
                raise RuntimeError("the head would not build")

        with mock.patch.object(hud_module, "HoloAvatar", Broken):
            from PyQt6.QtWidgets import QApplication

            app = QApplication.instance() or QApplication(['batman-tests'])
            built = hud_module.HudCanvas("face.png")
        self.assertIsNone(built._avatar)
        self.assertIn("the head would not build", built.avatar_error)


@NEEDS_QT
class CornerColourTests(unittest.TestCase):
    """The corner window uses the palette's own hex values, so a theme change reaches it."""

    def test_the_corner_window_wears_the_current_colours(self):
        from PyQt6.QtWidgets import QApplication
        from gui.corner_companion import CornerCompanion
        from gui.theme import current_palette

        app = QApplication.instance() or QApplication(['batman-tests'])
        window = CornerCompanion(character="Mira")
        sheet = window.styleSheet()
        palette = current_palette()
        self.assertIn(palette["PRI"], sheet)
        self.assertIn(palette["BG"], sheet)
        window.close()


if __name__ == "__main__":
    unittest.main()
