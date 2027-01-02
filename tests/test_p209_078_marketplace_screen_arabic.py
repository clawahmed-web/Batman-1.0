"""The marketplace screen in Arabic: the title, the four states, the search, the install button and
the three answers it gives after an install.

Nothing on this screen had Arabic: not the title, not the search hint, not the four state words,
not the install button, not "no problems in the catalogue", not the line that says where an entry
was installed. The entry names, versions and descriptions come from the catalogue itself and stay
as the catalogue wrote them; everything the screen says in its own voice is Arabic.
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

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON", "INSTALL"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def english_sentences(text):
    """Runs of three or more Latin words with no Arabic around them."""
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


def a_catalogue(place: Path) -> Path:
    (place / "plugins").mkdir(parents=True, exist_ok=True)
    folder = place / "here"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.json").write_text(json.dumps({
        "name": "note_taker", "version": "1.0.0", "entry": "plugin.py",
        "description": "Takes notes and keeps them.", "capabilities": ["read_files"]}),
        encoding="utf-8")
    (folder / "plugin.py").write_text("def run(parameters):\n    return 'ok'\n", encoding="utf-8")
    path = place / "marketplace.json"
    path.write_text(json.dumps({"automations": [
        {"name": "note_taker", "version": "1.0.0", "description": "Takes notes",
         "capabilities": ["read_files"], "source": "here"},
        {"name": "remote", "version": "1.0.0", "description": "From a link",
         "capabilities": ["read_files"], "source": "https://example.invalid/x.zip"},
    ]}), encoding="utf-8")
    return path


def a_screen(language="ar"):
    from gui.marketplace_screen import MarketplaceScreen

    qt_app()
    place = Path(tempfile.mkdtemp())
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    screen = MarketplaceScreen(catalogue=a_catalogue(place), plugins_dir=place / "plugins")
    return screen, place, patcher


@NEEDS_QT
class TheMarketplaceScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self.screen, self.place, patcher = a_screen()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)
        self.addCleanup(lambda: shutil.rmtree(self.place, ignore_errors=True))

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_search_hint_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.search.placeholderText()),
                        self.screen.search.placeholderText())

    def test_every_state_word_is_arabic(self):
        from gui.marketplace_screen import state_word

        for state in ("installed", "available", "link", "problem"):
            word = state_word(state)
            self.assertTrue(_ARABIC.search(word), f"{state} still reads {word!r}")

    def test_the_install_button_is_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_problems_line_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.problems_label.text()),
                        self.screen.problems_label.text())

    def test_the_install_answer_is_arabic(self):
        self.screen.install("note_taker")
        said = self.screen.status.text()
        self.assertTrue(_ARABIC.search(said), said)

    def test_a_missing_entry_is_refused_in_arabic(self):
        self.screen.install("nothing_here")
        said = self.screen.status.text()
        self.assertTrue(_ARABIC.search(said), said)

    def test_the_screen_says_nothing_in_english_of_its_own(self):
        said = [self.screen.windowTitle(), self.screen.search.placeholderText(),
                self.screen.problems_label.text(), self.screen.status.text()]
        said += [row["label"].text().splitlines()[-1] for row in self.screen.rows]
        said += [button.text() for button in self.screen.findChildren(type(self.screen.search))]
        for text in said:
            self.assertEqual(english_sentences(text), [], f"this is English: {text!r}")

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheEnglishMarketplaceScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        from gui.marketplace_screen import STATE_WORDS

        screen, place, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.addCleanup(lambda: shutil.rmtree(place, ignore_errors=True))
        self.assertEqual(screen.windowTitle(), "Marketplace")
        self.assertEqual(screen.search.placeholderText(), "Search automations")
        self.assertIn(STATE_WORDS["link"], screen.rows[1]["label"].text())
        self.assertIn("Asks for: read_files", screen.rows[0]["label"].text())
        self.assertEqual(screen.problems_label.text(), "No problems in the catalogue.")
