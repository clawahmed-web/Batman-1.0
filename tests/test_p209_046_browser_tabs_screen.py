"""The tab screen tells the truth about a browser: what is open, and when nothing is.

The pages the assistant opens are real browser tabs, and this screen is the only place in the
program that says which ones. The cases that matter are the honest ones: a browser that is not
running must read as "nothing to show, and nothing was started", a tab that is gone must not stay
listed, and closing must say how many it closed rather than look like it worked.

No browser is started and no network is touched: the screen is handed a fake with the same three
methods the real one has, which is how every branch gets exercised.
"""
from __future__ import annotations

import importlib.util
import unittest

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; browser-tabs installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


class FakeTab:
    def __init__(self, tab_id, url, title=""):
        self.id = tab_id
        self.url = url
        self.title = title


class FakeBrowser:
    """The three things the screen is allowed to ask of a browser."""

    def __init__(self, tabs=None, fail=None):
        self._tabs = list(tabs or [])
        self.fail = fail
        self.switched = []
        self.closed = []

    def list(self):
        if self.fail == "list":
            raise RuntimeError("no browser is answering on port 9333")
        return list(self._tabs)

    def switch(self, tab_id):
        if self.fail == "switch":
            raise RuntimeError("the browser went away")
        self.switched.append(tab_id)

    def close(self, tab_id):
        if self.fail == "close":
            raise RuntimeError("the browser went away")
        self.closed.append(tab_id)
        self._tabs = [tab for tab in self._tabs if tab.id != tab_id]

    def close_all(self):
        closed = len(self._tabs)
        self.closed.extend(tab.id for tab in self._tabs)
        self._tabs = []
        return closed


class TheScreenTests(unittest.TestCase):
    """What it shows, and what it refuses to pretend."""

    def screen(self, browser):
        qt_app()
        from gui.browser_tabs_screen import BrowserTabsScreen

        return BrowserTabsScreen(tabs_factory=lambda: browser)

    @NEEDS_QT
    def test_it_lists_the_tabs_the_browser_says_are_open(self):
        browser = FakeBrowser([FakeTab("a", "https://ar.wikipedia.org/wiki/x", "Wikipedia"),
                               FakeTab("b", "https://example.org/pictures", "Pictures")])
        screen = self.screen(browser)
        try:
            self.assertEqual(len(screen.tabs()), 2)
            self.assertIn("Wikipedia", screen.tabs()[0])
            self.assertIn("https://example.org/pictures", screen.tabs()[1])
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_tab_is_not_named_twice(self):
        browser = FakeBrowser([FakeTab("a", "https://one", "https://one"),
                               FakeTab("b", "about:blank")])
        screen = self.screen(browser)
        try:
            self.assertEqual(screen.tabs(), ["https://one", "about:blank"])
        finally:
            screen.close()

    @NEEDS_QT
    def test_no_browser_running_says_so_and_starts_nothing(self):
        screen = self.screen(FakeBrowser(fail="list"))
        try:
            self.assertEqual(screen.tabs(), [])
            self.assertIn("No controlled browser", screen.detail())
            self.assertIn("Nothing was started", screen.detail())
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_running_browser_with_no_page_says_that_instead(self):
        screen = self.screen(FakeBrowser([]))
        try:
            self.assertEqual(screen.tabs(), [])
            self.assertIn("no page open", screen.detail())
        finally:
            screen.close()

    @NEEDS_QT
    def test_switching_asks_the_browser_for_that_tab(self):
        browser = FakeBrowser([FakeTab("a", "https://one"), FakeTab("b", "https://two")])
        screen = self.screen(browser)
        try:
            screen._list.setCurrentRow(1)
            result = screen.switch_to_selected()
            self.assertTrue(result["ok"])
            self.assertEqual(browser.switched, ["b"])
        finally:
            screen.close()

    @NEEDS_QT
    def test_closing_one_tab_closes_that_tab_and_the_list_follows(self):
        browser = FakeBrowser([FakeTab("a", "https://one"), FakeTab("b", "https://two")])
        screen = self.screen(browser)
        try:
            screen._list.setCurrentRow(0)
            result = screen.close_selected()
            self.assertTrue(result["ok"])
            self.assertEqual(browser.closed, ["a"])
            self.assertEqual(len(screen.tabs()), 1)
            self.assertIn("https://two", screen.tabs()[0])
        finally:
            screen.close()

    @NEEDS_QT
    def test_closing_everything_says_how_many_it_closed(self):
        browser = FakeBrowser([FakeTab("a", "https://one"), FakeTab("b", "https://two")])
        screen = self.screen(browser)
        try:
            self.assertEqual(screen.close_all(), 2)
            self.assertIn("Closed 2", screen.detail())
            self.assertEqual(screen.tabs(), [])
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_browser_that_goes_away_mid_close_is_reported_not_hidden(self):
        browser = FakeBrowser([FakeTab("a", "https://one")], fail="close")
        screen = self.screen(browser)
        try:
            result = screen.close_selected()
            self.assertFalse(result["ok"])
            self.assertIn("not closed", screen.detail())
        finally:
            screen.close()

    @NEEDS_QT
    def test_an_empty_screen_is_a_message_not_a_frame_around_nothing(self):
        screen = self.screen(FakeBrowser(fail="list"))
        try:
            self.assertFalse(screen._list.isVisible(),
                             "an empty list is a big frame around nothing")
            self.assertTrue(screen._empty.text().strip())
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_list_appears_when_it_has_rows(self):
        screen = self.screen(FakeBrowser([FakeTab("a", "https://one")]))
        try:
            screen.show()
            self.assertTrue(screen._list.isVisibleTo(screen))
            self.assertEqual(screen._empty.text(), "")
        finally:
            screen.close()

    @NEEDS_QT
    def test_buttons_that_cannot_do_anything_are_hidden(self):
        screen = self.screen(FakeBrowser(fail="list"))
        try:
            screen.show()
            for button in (screen._switch_btn, screen._close_btn, screen._close_all_btn):
                self.assertFalse(button.isVisibleTo(screen),
                                 "a button that does nothing is not shown for decoration")
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_buttons_come_back_when_there_is_a_tab(self):
        screen = self.screen(FakeBrowser([FakeTab("a", "https://one")]))
        try:
            screen.show()
            for button in (screen._switch_btn, screen._close_btn, screen._close_all_btn):
                self.assertTrue(button.isVisibleTo(screen))
                self.assertTrue(button.isEnabled())
        finally:
            screen.close()

    @NEEDS_QT
    def test_it_wears_the_dark_sheet(self):
        screen = self.screen(FakeBrowser([]))
        try:
            self.assertTrue(screen.styleSheet().strip())
        finally:
            screen.close()
