"""The copy-settings screen in Arabic: the title, the two pickers, the keys line, the conflict rows,
the two buttons and every answer it gives after settling or copying.

Assistant names, setting names and their values are the program's own identifiers and stay as they
are; everything the screen says in its own voice is Arabic.
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; assistant-copy installs it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON", "COPY", "CLOSE"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None

SETTINGS = {"alfred": {"voice": "Charon"}, "jarvis": {"voice": "Puck"}, "edith": {"voice": "Kore"}}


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


def a_screen(language="ar", settings=None):
    from gui.assistant_copy_screen import AssistantCopyScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    rows = {key: dict(value) for key, value in (settings or SETTINGS).items()}
    return AssistantCopyScreen(settings=rows), patcher


@NEEDS_QT
class TheCopyScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self.screen, patcher = a_screen()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_every_button_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton) if button.text()]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])

    def test_the_keys_line_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._keys.text()), self.screen._keys.text())

    def test_the_conflict_row_is_arabic(self):
        from PyQt6.QtWidgets import QLabel

        rows = [label.text() for label in self.screen._conflicts.findChildren(QLabel) if label.text()]
        self.assertTrue(rows)
        for text in rows:
            self.assertTrue(_ARABIC.search(text), text)

    def test_settling_a_difference_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        button = self.screen._conflicts.findChildren(QPushButton)[0]
        button.click()
        self.assertTrue(_ARABIC.search(self.screen._result.text()), self.screen._result.text())

    def test_the_copy_answer_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        self.screen._conflicts.findChildren(QPushButton)[0].click()
        for button in self.screen.findChildren(QPushButton):
            if button.text() and "نسخ" in button.text():
                button.click()
                break
        self.assertTrue(_ARABIC.search(self.screen._result.text()), self.screen._result.text())

    def test_the_screen_says_nothing_in_english_of_its_own(self):
        from PyQt6.QtWidgets import QLabel, QPushButton

        said = [self.screen.windowTitle(), self.screen._keys.text(), self.screen._result.text()]
        said += [label.text() for label in self.screen.findChildren(QLabel) if label.text()]
        said += [button.text() for button in self.screen.findChildren(QPushButton) if button.text()]
        said += [button.accessibleName() for button in self.screen.findChildren(QPushButton)
                 if button.accessibleName()]
        for text in said:
            self.assertEqual(english_sentences(text), [], f"this is English: {text!r}")

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheEnglishCopyScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.assertEqual(screen.windowTitle(), "Copy settings between assistants")
        self.assertIn("A copy touches", screen._keys.text())
        from PyQt6.QtWidgets import QPushButton

        self.assertIn("CLOSE", [b.text() for b in screen.findChildren(QPushButton)])
        self.assertIn("COPY WHAT DOES NOT DIFFER",
                      [b.text() for b in screen.findChildren(QPushButton)])
