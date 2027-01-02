"""The corner says where the result is open, and can bring that tab back.

Ahmed asked for the results to open in front of the small character. A real tab elsewhere in the
browser is not "in front of it" unless the corner names that tab and can put it in front again -
which is also the answer to "how do I get back to it" when the browser has been switched away.

The window hands the corner a callback, so the corner never drives a browser itself; these tests
hold it to that, and to saying nothing when there is no tab to name.
"""
from __future__ import annotations

import importlib.util
import unittest

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; corner-tab installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


def corner():
    qt_app()
    from gui.corner_companion import CornerCompanion, Page

    return CornerCompanion(character="ALFRED", pages=[Page("عنوان", "نص")])


class TheNoticeTests(unittest.TestCase):
    @NEEDS_QT
    def test_it_says_which_tab_holds_the_result(self):
        window = corner()
        try:
            window.notice("The result is open in tab 2: Batman", "tab-2", lambda tab: None)
            self.assertIn("tab 2", window.notice_text())
            self.assertEqual(window.noticed_tab(), "tab-2")
        finally:
            window.close()

    @NEEDS_QT
    def test_the_button_appears_only_when_there_is_a_tab_and_a_way_to_reach_it(self):
        window = corner()
        try:
            window.show()
            window.notice("The result is open in tab 2", "tab-2", lambda tab: None)
            self.assertTrue(window._show_tab_button.isVisibleTo(window))

            window.notice("The result is open in tab 2", "", None)
            self.assertFalse(window._show_tab_button.isVisibleTo(window))
        finally:
            window.close()

    @NEEDS_QT
    def test_a_click_asks_the_caller_for_that_tab(self):
        window = corner()
        asked = []
        try:
            window.notice("The result is open in tab 2", "tab-2", asked.append)
            result = window.show_noticed_tab()
            self.assertTrue(result["ok"])
            self.assertEqual(asked, ["tab-2"])
        finally:
            window.close()

    @NEEDS_QT
    def test_a_browser_that_has_gone_away_is_reported_not_hidden(self):
        window = corner()
        try:
            def gone(tab):
                raise RuntimeError("no browser is answering on port 9333")

            window.notice("The result is open in tab 2", "tab-2", gone)
            result = window.show_noticed_tab()
            self.assertFalse(result["ok"])
            self.assertIn("not brought to the front", window.notice_text())
        finally:
            window.close()

    @NEEDS_QT
    def test_nothing_named_means_nothing_to_show(self):
        window = corner()
        try:
            self.assertFalse(window.show_noticed_tab()["ok"])
        finally:
            window.close()

    @NEEDS_QT
    def test_the_character_stays_where_it_was(self):
        window = corner()
        try:
            before = window.corner_size()
            window.notice("The result is open in tab 2", "tab-2", lambda tab: None)
            self.assertEqual(window.corner_size(), before)
        finally:
            window.close()
