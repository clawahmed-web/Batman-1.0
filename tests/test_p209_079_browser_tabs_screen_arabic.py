"""The browser-tabs screen in Arabic: the title, the paragraph at the top, the five buttons, the
three empty states and every answer after switching or closing.

The tab titles and addresses are the browser's own words and stay as they are; everything the
screen says in its own voice is Arabic.
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; browser-tabs installs it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def english_sentences(text):
    run, found = [], []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            run.append(word)
            continue
        if len(run) >= 3:
            found.append(" ".join(run))
        run = []
    if len(run) >= 3:
        found.append(" ".join(run))
    return found


class FakeTab:
    def __init__(self, tab_id, url, title=""):
        self.id = tab_id
        self.url = url
        self.title = title


class FakeBrowser:
    def __init__(self, tabs=None, fail=None):
        self._tabs = list(tabs or [])
        self.fail = fail

    def list(self):
        if self.fail == "list":
            raise RuntimeError("no browser is answering on port 9333")
        return list(self._tabs)

    def switch(self, tab_id):
        if self.fail == "switch":
            raise RuntimeError("the browser went away")

    def close(self, tab_id):
        if self.fail == "close":
            raise RuntimeError("the browser went away")
        self._tabs = [tab for tab in self._tabs if tab.id != tab_id]

    def close_all(self):
        closed = len(self._tabs)
        self._tabs = []
        return closed


def a_screen(browser, language="ar"):
    from gui.browser_tabs_screen import BrowserTabsScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return BrowserTabsScreen(tabs_factory=lambda: browser), patcher


@NEEDS_QT
class TheTabsScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self.browser = FakeBrowser([FakeTab("a", "https://example.org/pictures", "Wikipedia"),
                                    FakeTab("b", "https://example.test")])
        self.screen, patcher = a_screen(self.browser)
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_every_button_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])

    def test_the_paragraph_at_the_top_is_arabic(self):
        from PyQt6.QtWidgets import QLabel

        heads = [label.text() for label in self.screen.findChildren(QLabel)
                 if label.text() and len(label.text()) > 60]
        self.assertTrue(heads)
        for text in heads:
            self.assertTrue(_ARABIC.search(text), text)

    def test_the_count_line_is_arabic(self):
        said = self.screen.detail()
        self.assertTrue(_ARABIC.search(said), said)
        # Two tabs is the dual form, which carries the number in the word and prints no digit.
        self.assertIn("تبويبان", said)

    def test_the_count_line_takes_the_form_the_number_asks_for(self):
        from gui.browser_tabs_screen import counted, COUNT_KEYS

        self.assertIn("تبويب واحد", counted(COUNT_KEYS, 1))
        self.assertIn("تبويبان", counted(COUNT_KEYS, 2))
        self.assertIn("3 تبويبات", counted(COUNT_KEYS, 3))
        self.assertIn("11 تبويبًا", counted(COUNT_KEYS, 11))

    def test_the_closed_line_takes_the_form_the_number_asks_for(self):
        from gui.browser_tabs_screen import counted, CLOSED_KEYS

        self.assertIn("تبويب واحد", counted(CLOSED_KEYS, 1))
        self.assertIn("تبويبان", counted(CLOSED_KEYS, 2))
        self.assertIn("5 تبويبات", counted(CLOSED_KEYS, 5))

    def test_switching_says_what_happened_in_arabic(self):
        self.screen.switch_to_selected()
        self.assertTrue(_ARABIC.search(self.screen.detail()), self.screen.detail())

    def test_closing_says_what_happened_in_arabic(self):
        self.screen.close_selected()
        self.assertTrue(_ARABIC.search(self.screen.detail()), self.screen.detail())

    def test_closing_all_says_how_many_in_arabic(self):
        self.screen.close_all()
        said = self.screen.detail()
        self.assertTrue(_ARABIC.search(said), said)
        self.assertIn("تبويبان", said)

    def test_a_failing_browser_is_reported_in_arabic(self):
        screen, patcher = a_screen(FakeBrowser(fail="list"))
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        said = screen.detail()
        self.assertTrue(_ARABIC.search(said), said)

    def test_a_running_browser_with_nothing_open_is_arabic(self):
        screen, patcher = a_screen(FakeBrowser([]))
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.assertTrue(_ARABIC.search(screen.detail()), screen.detail())

    def test_the_screen_says_nothing_in_english_of_its_own(self):
        from PyQt6.QtWidgets import QLabel, QPushButton

        said = [self.screen.windowTitle(), self.screen.detail()]
        said += [label.text() for label in self.screen.findChildren(QLabel) if label.text()]
        said += [button.text() for button in self.screen.findChildren(QPushButton)]
        for text in said:
            self.assertEqual(english_sentences(text), [], f"this is English: {text!r}")

    def test_the_count_line_starts_at_the_right_edge(self):
        """A line that starts with a number must start at the right, or the sentence reads backwards.

        Measured in pixels rather than judged by eye: the ink of the line has to reach the right
        edge of its box and must not begin at the left one.
        """
        self.screen.show()
        qt_app().processEvents()
        self.screen.adjustSize()
        qt_app().processEvents()
        box = self.screen._detail
        place = box.geometry()
        image = self.screen.grab().toImage()
        left = right = None
        for x in range(image.width()):
            for y in range(place.top() + 4, place.top() + place.height() - 4):
                colour = image.pixelColor(x, y)
                if colour.red() + colour.green() + colour.blue() > 300:
                    left = x if left is None else left
                    right = x
                    break
        self.assertIsNotNone(left, "the line drew nothing")
        self.assertGreater(right, image.width() - 40,
                           f"the line stops at x={right} of {image.width()}, so it is not at the right edge")
        self.assertGreater(left, image.width() * 0.3,
                           f"the line starts at x={left} of {image.width()}, so the number sits on the left")

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheEnglishTabsScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_screen(FakeBrowser([FakeTab("a", "https://one", "One")]), "en")
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.assertEqual(screen.windowTitle(), "BROWSER TABS")
        self.assertIn("1 tab open", screen.detail())

        screen.close_all()
        self.assertIn("Closed 1", screen.detail())

        empty, patcher2 = a_screen(FakeBrowser([]), "en")
        self.addCleanup(patcher2.stop)
        self.addCleanup(empty.close)
        self.assertIn("no page open", empty.detail())

        broken, patcher3 = a_screen(FakeBrowser(fail="list"), "en")
        self.addCleanup(patcher3.stop)
        self.addCleanup(broken.close)
        self.assertIn("No controlled browser", broken.detail())
        self.assertIn("Nothing was started", broken.detail())
