"""The quality screen in Arabic: the title, the three case fields, the add button, the count line
and every answer it gives after adding a case or scoring an answer.

Case names, points and forbidden words are what the person wrote into the cases file and stay as
they are; everything the screen says in its own voice is Arabic.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import quality_eval

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; quality installs it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None

CASES = [
    {"name": "mentions the date", "points": ["12 May"], "forbidden": ["maybe"]},
    {"name": "no promises", "points": ["I checked"], "threshold": 0.5},
]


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


def a_screen(language="ar", answer="The date is 12 May and I checked it.", cases=CASES):
    from gui.quality_screen import QualityScreen

    qt_app()
    place = Path(tempfile.mkdtemp())
    path = place / quality_eval.CASES_FILE
    if cases is not None:
        path.write_text(json.dumps(cases), encoding="utf-8")
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return QualityScreen(cases_path=path, answer=answer), place, patcher


@NEEDS_QT
class TheQualityScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self.screen, self.place, patcher = a_screen()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)
        self.addCleanup(lambda: shutil.rmtree(self.place, ignore_errors=True))

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_every_button_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton) if button.text()]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_every_placeholder_and_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        said = []
        for widget in self.screen.findChildren(QWidget):
            said += [widget.accessibleName(), widget.accessibleDescription()]
            if callable(getattr(widget, "placeholderText", None)):
                said.append(widget.placeholderText())
        missing = [text for text in said if text and not _ARABIC.search(text)]
        self.assertEqual(missing, [])

    def test_the_count_line_takes_the_form_the_number_asks_for(self):
        from gui.quality_screen import FOUND_KEYS, count_form
        from core.i18n import t

        self.assertIn("حالة واحدة", t(FOUND_KEYS[count_form(1)], count=1))
        self.assertIn("حالتان", t(FOUND_KEYS[count_form(2)], count=2))
        self.assertIn("4 حالات", t(FOUND_KEYS[count_form(4)], count=4))
        self.assertIn("11 حالة", t(FOUND_KEYS[count_form(11)], count=11))
        self.assertTrue(_ARABIC.search(self.screen.headline()), self.screen.headline())

    def test_a_scored_answer_is_reported_in_arabic(self):
        self.screen.check()
        said = self.screen.detail()
        self.assertTrue(_ARABIC.search(said), said)

    def test_a_saved_case_is_reported_in_arabic(self):
        self.screen.add_case("a new one", "the date", "maybe")
        said = self.screen.detail()
        self.assertTrue(_ARABIC.search(said), said)

    def test_a_refused_case_is_reported_in_arabic(self):
        self.screen.add_case("mentions the date", "the date")
        said = self.screen.detail()
        self.assertTrue(_ARABIC.search(said), said)

    def test_no_cases_file_is_explained_in_arabic(self):
        screen, place, patcher = a_screen(cases=None)
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.addCleanup(lambda: shutil.rmtree(place, ignore_errors=True))
        self.assertTrue(_ARABIC.search(screen.headline()), screen.headline())

    def test_the_screen_says_nothing_in_english_of_its_own(self):
        from PyQt6.QtWidgets import QLabel, QPushButton

        said = [self.screen.windowTitle(), self.screen.headline()]
        said += [label.text() for label in self.screen.findChildren(QLabel) if label.text()]
        said += [button.text() for button in self.screen.findChildren(QPushButton) if button.text()]
        for text in said:
            self.assertEqual(english_sentences(text), [], f"this is English: {text!r}")

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheEnglishQualityScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, place, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.addCleanup(lambda: shutil.rmtree(place, ignore_errors=True))
        self.assertEqual(screen.windowTitle(), "Check the last answer")
        self.assertIn("2 cases to check against.", screen.headline())
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in screen.findChildren(QPushButton)]
        self.assertIn("ADD A CASE", words)
        self.assertIn("Score it", words)
        self.assertEqual(screen._new_name.placeholderText(), "case name")
