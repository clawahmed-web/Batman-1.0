"""Real browser tabs: the tab logic against a fake browser, and the addresses it builds.

The point of the fake is that every decision - open, list, switch, close, stop at the limit, refuse
a bad address - is made by the same code a real Chrome talks to. What the fake cannot prove is that
Chrome answers the way this module expects; that is what the guarded test at the bottom is for, and
it runs only when a browser is there to be asked.
"""
from __future__ import annotations

import os
import unittest
import urllib.parse
from unittest import mock

from core import browser_tabs


class FakeBrowser:
    """The parts of Chrome's debugging API that this module uses, and nothing else."""

    def __init__(self, *, answers: bool = True):
        self.answers = answers
        self.tabs: list[dict] = []
        self.front = ""
        self.calls: list[tuple] = []
        self._next = 0

    def request(self, method: str, path: str):
        self.calls.append((method, path))
        if not self.answers:
            raise browser_tabs.TabError("no browser is answering")
        if path == "/json/version":
            return {"Browser": "Fake/1.0"}
        if path.startswith("/json/list"):
            listing = [{"type": "page", **tab} for tab in self.tabs]
            listing.append({"type": "service_worker", "id": "worker", "url": "https://example.org"})
            return listing
        if path.startswith("/json/new?"):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
            url = (query.get("url") or [""])[0]
            self._next += 1
            tab = {"id": f"tab{self._next}", "url": url, "title": f"title {self._next}"}
            self.tabs.append(tab)
            self.front = tab["id"]
            return dict(tab)
        if path.startswith("/json/activate/"):
            self.front = urllib.parse.unquote(path.rsplit("/", 1)[-1])
            return "Target activated"
        if path.startswith("/json/close/"):
            wanted = urllib.parse.unquote(path.rsplit("/", 1)[-1])
            self.tabs = [tab for tab in self.tabs if tab["id"] != wanted]
            return "Target is closing"
        raise browser_tabs.TabError(f"the fake does not answer {path}")


class AddressTests(unittest.TestCase):
    def test_a_web_address_is_taken(self):
        self.assertEqual(browser_tabs.checked_url(" https://ar.wikipedia.org/wiki/x "),
                         "https://ar.wikipedia.org/wiki/x")

    def test_other_schemes_are_refused(self):
        for bad in ("javascript:alert(1)", "file:///C:/Windows/System32", "", "https://", "ftp://x.org"):
            with self.subTest(bad=bad):
                with self.assertRaises(browser_tabs.TabError):
                    browser_tabs.checked_url(bad)

    def test_the_answer_addresses_come_out_in_order_and_once_each(self):
        text = ("first https://a.example/page. then https://b.example/x, "
                "again https://a.example/page and not http://localhost")
        self.assertEqual(browser_tabs.urls_in(text),
                         ["https://a.example/page", "https://b.example/x"])

    def test_an_address_on_this_machine_is_not_opened_from_an_answer(self):
        text = "http://127.0.0.1:8080/admin https://a.example/one http://localhost/x"
        self.assertEqual(browser_tabs.urls_in(text), ["https://a.example/one"])

    def test_a_limit_holds_on_the_addresses(self):
        text = " ".join(f"https://site{i}.example/x" for i in range(9))
        self.assertEqual(len(browser_tabs.urls_in(text, limit=2)), 2)

    def test_an_arabic_question_goes_to_arabic_wikipedia(self):
        self.assertIn("ar.wikipedia.org", browser_tabs.wikipedia_url("أحمد زويل"))
        self.assertIn("en.wikipedia.org", browser_tabs.wikipedia_url("Ahmed Zewail"))

    def test_the_tabs_are_the_answer_then_wikipedia_then_pictures(self):
        tabs = browser_tabs.tabs_for("أحمد زويل", "Source: https://a.example/one")
        self.assertEqual(tabs[0], "https://a.example/one")
        self.assertIn("ar.wikipedia.org", tabs[1])
        self.assertIn("tbm=isch", tabs[2])

    def test_pictures_and_wikipedia_can_be_left_out(self):
        tabs = browser_tabs.tabs_for("x", "https://a.example/one", images=False, wikipedia=False)
        self.assertEqual(tabs, ["https://a.example/one"])

    def test_the_limit_caps_the_tabs(self):
        text = " ".join(f"https://site{i}.example/x" for i in range(8))
        self.assertEqual(len(browser_tabs.tabs_for("q", text, limit=3)), 3)


class TabTests(unittest.TestCase):
    def setUp(self):
        self.browser = FakeBrowser()
        self.tabs = browser_tabs.Tabs(self.browser, limit=3)

    def test_open_returns_the_real_tab(self):
        tab = self.tabs.open("https://ar.wikipedia.org/wiki/أحمد_زويل")
        self.assertEqual(tab.id, "tab1")
        self.assertEqual(tab.url, "https://ar.wikipedia.org/wiki/أحمد_زويل")
        self.assertEqual(self.browser.calls[-1][0], "PUT")

    def test_open_refuses_a_bad_address_before_touching_the_browser(self):
        with self.assertRaises(browser_tabs.TabError):
            self.tabs.open("javascript:alert(1)")
        self.assertEqual(self.browser.calls, [])

    def test_list_leaves_out_what_is_not_a_page(self):
        self.tabs.open("https://a.example/")
        self.assertEqual([tab.id for tab in self.tabs.list()], ["tab1"])

    def test_switching_brings_the_asked_for_tab_to_the_front(self):
        self.tabs.open("https://a.example/")
        self.tabs.open("https://b.example/")
        self.tabs.open("https://c.example/")
        switched = self.tabs.switch_to_index(1)
        self.assertEqual(switched.url, "https://a.example/")
        self.assertEqual(self.browser.front, "tab1")

    def test_switching_to_a_tab_that_is_not_there_says_so(self):
        self.tabs.open("https://a.example/")
        with self.assertRaises(browser_tabs.TabError):
            self.tabs.switch_to_index(4)

    def test_closing_removes_the_tab(self):
        self.tabs.open("https://a.example/")
        self.tabs.close("tab1")
        self.assertEqual(self.tabs.list(), [])

    def test_opening_many_stops_at_the_limit(self):
        opened = self.tabs.open_many([f"https://site{i}.example/" for i in range(6)])
        self.assertEqual(len(opened), 3)
        self.assertEqual(len(self.browser.tabs), 3)

    def test_one_bad_address_does_not_take_the_rest(self):
        opened = self.tabs.open_many(["javascript:alert(1)", "https://a.example/", ""])
        self.assertEqual([tab.url for tab in opened], ["https://a.example/"])

    def test_close_all_keeps_what_it_is_told_to_keep(self):
        self.tabs.open("https://a.example/")
        self.tabs.open("https://b.example/")
        closed = self.tabs.close_all(keep=["tab2"])
        self.assertEqual(closed, 1)
        self.assertEqual([tab.id for tab in self.tabs.list()], ["tab2"])


class OpenResultsTests(unittest.TestCase):
    def test_a_controlled_browser_opens_real_tabs(self):
        browser = FakeBrowser()
        with mock.patch.object(browser_tabs, "connect",
                               lambda *a, **k: browser_tabs.Tabs(browser, limit=5)):
            result = browser_tabs.open_results("أحمد زويل", "Source: https://a.example/one")
        self.assertEqual(result["mode"], "controlled")
        self.assertGreaterEqual(len(result["tabs"]), 3)
        self.assertTrue(any("wikipedia" in tab["url"] for tab in result["tabs"]))

    def test_without_a_browser_it_says_system_and_opens_one_address(self):
        def no_browser(*_a, **_k):
            raise browser_tabs.TabError("no Chrome or Edge on this machine to open tabs in")

        with mock.patch.object(browser_tabs, "connect", no_browser), \
             mock.patch("webbrowser.open", return_value=True) as opener:
            result = browser_tabs.open_results("q", "https://a.example/one")
        self.assertEqual(result["mode"], "system")
        self.assertEqual(result["tabs"], [{"url": "https://a.example/one"}])
        opener.assert_called_once_with("https://a.example/one")

    def test_nothing_to_open_is_said_plainly(self):
        result = browser_tabs.open_results("", "")
        self.assertEqual(result["mode"], "none")


@unittest.skipUnless(os.environ.get("BATMAN_REAL_BROWSER") == "1",
                     "set BATMAN_REAL_BROWSER=1 to drive a real Chrome")
class RealBrowserTests(unittest.TestCase):
    """Real tabs in a real Chrome. Not run by default: CI has no window to put them in."""

    def test_real_tabs_open_switch_and_close(self):
        port = int(os.environ.get("BATMAN_BROWSER_PORT", "9334"))
        try:
            tabs = browser_tabs.connect(port)
        except browser_tabs.TabError as exc:
            # A runner with no Chrome listening is a machine that cannot run this test, not a
            # product failure: the suite says so instead of turning the job red.
            self.skipTest(f"no browser is answering on port {port}: {exc}")
        opened = tabs.open_many(["https://ar.wikipedia.org/wiki/أحمد_زويل",
                                 "https://www.google.com/search?tbm=isch&q=أحمد+زويل"])
        self.assertEqual(len(opened), 2)
        listing = tabs.list()
        self.assertGreaterEqual(len(listing), 2)
        tabs.switch(opened[0].id)
        for tab in opened:
            tabs.close(tab.id)
        self.assertNotIn(opened[0].id, [tab.id for tab in tabs.list()])
