"""The offline screen in Arabic: the state, the three sections, the summary and the feature names.

Nothing on this screen had Arabic: not the title, not the three connection states, not the section
titles, not the check button. The feature names are identifiers out of `core.offline_capabilities`,
and the summary was one English sentence built from four numbers.
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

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
    words = []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            words.append(word)
    if not words:
        return []
    if not _ARABIC.search(text or ""):
        return [" ".join(words)] if len(words) >= 2 else []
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


def everything_shown(screen):
    from PyQt6.QtWidgets import QWidget

    texts = [screen.windowTitle()]
    for widget in screen.findChildren(QWidget):
        for text in (widget.accessibleName(), widget.accessibleDescription()):
            if text:
                texts.append(text)
        if callable(getattr(widget, "text", None)):
            try:
                value = widget.text()
            except TypeError:
                value = ""
            if isinstance(value, str) and value:
                texts.append(value)
        if callable(getattr(widget, "document", None)):
            try:
                texts.append(widget.toPlainText())
            except Exception:                      # noqa: BLE001
                pass
    return texts


def a_probe(online, tried="", detail=""):
    return lambda: {"state": "online" if online else "offline", "online": online,
                    "tried": tried, "detail": detail}


def a_screen(language, online=True):
    from gui.offline_screen import OfflineScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return OfflineScreen(probe=a_probe(online)), patcher


@NEEDS_QT
class TheOfflineScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_state_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._state.text()), self.screen._state.text())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_body_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._body.toPlainText()),
                        self.screen._body.toPlainText())

    def test_every_accessible_name_and_description_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        missing += [widget.accessibleDescription() for widget in self.screen.findChildren(QWidget)
                    if widget.accessibleDescription()
                    and not _ARABIC.search(widget.accessibleDescription())]
        self.assertEqual(missing, [])

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheFeatureNamesAreArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, online=True):
        screen, patcher = a_screen("ar", online)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def test_no_identifier_is_left_in_the_body(self):
        body = self.screen()._body.toPlainText()
        self.assertNotIn("chat_with_local_model", body)
        self.assertIn("الشات مع موديل محلي", body)

    def test_offline_says_what_needs_the_internet(self):
        body = self.screen(online=False)._body.toPlainText()
        self.assertTrue(_ARABIC.search(body), body)
        self.assertNotIn("need the internet", body)

    def test_the_summary_counts_are_still_numbers(self):
        from core import offline_capabilities

        body = self.screen()._body.toPlainText()
        self.assertIn(str(offline_capabilities.report(True)["total"]), body)


@NEEDS_QT
class NoEnglishSentenceSurvivesInArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, online=True):
        screen, patcher = a_screen("ar", online)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def assert_no_english(self, screen):
        offenders = []
        for text in everything_shown(screen):
            offenders.extend(english_sentences(text))
        self.assertEqual(offenders, [], f"English inside an Arabic screen: {offenders}")

    def test_connected(self):
        self.assert_no_english(self.screen())

    def test_offline(self):
        self.assert_no_english(self.screen(online=False))


@NEEDS_QT
class TheEnglishOfflineScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        from core import offline_capabilities

        screen, patcher = a_screen("en")
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "What works offline")
        self.assertTrue(screen._state.text().startswith("Connected —"), screen._state.text())
        self.assertIn("chat_with_local_model", screen._body.toPlainText())
        self.assertIn(offline_capabilities.summary(True), screen._body.toPlainText())


if __name__ == "__main__":
    unittest.main()


@NEEDS_QT
class TheBodyTakesTheRoomItNeeds(unittest.TestCase):
    """Eighteen features do not fit in a 320 pixel box, and a scrollbar in a small box inside a big
    window is worse than a tall window."""

    def a_measured_screen(self):
        screen, patcher = a_screen("ar")
        self.addCleanup(patcher.stop)
        screen.show()
        qt_app().processEvents()
        screen.adjustSize()
        qt_app().processEvents()
        return screen

    def test_the_body_is_taller_than_the_old_ceiling(self):
        screen = self.a_measured_screen()
        self.assertGreater(screen._body.height(), 320,
                           f"the body is {screen._body.height()}px tall, so the ceiling is back")

    def test_no_feature_is_hidden_behind_a_scrollbar(self):
        screen = self.a_measured_screen()
        bar = screen._body.verticalScrollBar()
        self.assertEqual(bar.maximum(), 0,
                         f"{bar.maximum()} lines are hidden behind the scrollbar")
