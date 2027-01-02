"""The log-check screen in Arabic: the title, the buttons, the head, the verdict and the detail.

The screen exists to prove a log file is clean. Every word on it was English - the three answers it
can give, the accessible names a blind person hears, and the reason a line is dirty, which comes
from `core.log_guard` as an English sentence ("prompt was written in the clear"). The reasons now
carry a key with their values, so the screen says them in the user's language while the field name
and the line number stay exact.
"""
from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
#: Words that are a name, not a sentence: they may sit inside an Arabic line as they are.
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON"}
#: Characters that make a token a value rather than a word: an address, a path, a version.
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def _latin_words(text):
    words = []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'")
        if not word or word in _NAMES or _VALUE_CHARS.search(word):
            continue
        if _LATIN_WORD.match(word):
            words.append(word)
    return words


def english_sentences(text):
    """A whole English line, or three Latin words in a row inside an Arabic one.

    Two rules, because the leak takes two shapes: a sentence that is English on its own ("line 7:
    a password"), and an English phrase dropped into an Arabic line ("ابعت: magic packet sent").
    Values are not words: a MAC, an address, a port and a field name all pass.
    """
    words = _latin_words(text)
    if not words:
        return []
    if not _ARABIC.search(text or ""):
        return [" ".join(words)] if len(words) >= 2 else []
    run, found = [], []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'")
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
    """Every word on the screen a person can see or hear."""
    from PyQt6.QtWidgets import QWidget

    texts = [screen.windowTitle()]
    for widget in screen.findChildren(QWidget):
        for text in (widget.accessibleName(), widget.accessibleDescription()):
            if text:
                texts.append(text)
        for getter in ("text", "placeholderText"):
            method = getattr(widget, getter, None)
            if callable(method):
                try:
                    value = method()
                except TypeError:
                    continue
                if isinstance(value, str) and value:
                    texts.append(value)
        if callable(getattr(widget, "document", None)):
            try:
                texts.append(widget.toPlainText())
            except Exception:                      # noqa: BLE001 — not every widget has text
                pass
    return texts


def a_screen(language):
    from gui.log_check_screen import LogCheckScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return LogCheckScreen(), patcher


def a_dirty_log(folder, row):
    path = Path(folder) / "app.log"
    path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


@NEEDS_QT
class TheLogCheckScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_head_is_arabic(self):
        from PyQt6.QtWidgets import QLabel

        heads = [label.text() for label in self.screen.findChildren(QLabel) if label.text()]
        self.assertTrue(heads)
        for text in heads:
            self.assertTrue(_ARABIC.search(text), f"this label is not Arabic: {text!r}")

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)

    def test_the_detail_box_is_aligned_right_even_though_it_keeps_its_own_direction(self):
        from PyQt6.QtCore import Qt

        option = self.screen._detail.document().defaultTextOption()
        self.assertEqual(option.alignment(), Qt.AlignmentFlag.AlignRight)


@NEEDS_QT
class TheThreeAnswersAreArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_a_clean_file_says_so_in_arabic(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.log"
            path.write_text('{"event": "update", "status": "ok"}\n', encoding="utf-8")
            self.screen.check(path)
        self.assertTrue(_ARABIC.search(self.screen.verdict()), self.screen.verdict())
        self.assertNotIn("Clean:", self.screen.verdict())

    def test_a_dirty_file_names_the_line_in_arabic_and_keeps_the_field(self):
        with tempfile.TemporaryDirectory() as folder:
            path = a_dirty_log(folder, {"event": "turn", "prompt": "hello"})
            self.screen.check(path)
        verdict = self.screen.verdict()
        detail = self.screen.detail()
        self.assertTrue(_ARABIC.search(verdict), verdict)
        self.assertIn("1", verdict)
        self.assertTrue(_ARABIC.search(detail), detail)
        self.assertIn("1", detail)
        self.assertIn("prompt", detail, "the field name is the fact; it must survive translation")

    def test_a_file_it_cannot_read_says_so_in_arabic(self):
        with tempfile.TemporaryDirectory() as folder:
            self.screen.check(Path(folder) / "missing.log")
        self.assertTrue(_ARABIC.search(self.screen.verdict()), self.screen.verdict())


@NEEDS_QT
class NoEnglishSentenceSurvivesInArabic(unittest.TestCase):
    """An Arabic screen that carries one whole English line is still an English screen."""

    def setUp(self):
        self._kept = []

    def screen(self):
        screen, patcher = a_screen("ar")
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def assert_no_english(self, screen):
        offenders = []
        for text in everything_shown(screen):
            offenders.extend(english_sentences(text))
        self.assertEqual(offenders, [], f"English inside an Arabic screen: {offenders}")

    def test_the_screen_as_it_opens(self):
        self.assert_no_english(self.screen())

    def test_after_a_dirty_file(self):
        screen = self.screen()
        with tempfile.TemporaryDirectory() as folder:
            path = a_dirty_log(folder, {"event": "turn", "prompt": "hello"})
            screen.check(path)
        self.assert_no_english(screen)

    def test_after_a_file_it_cannot_read(self):
        screen = self.screen()
        with tempfile.TemporaryDirectory() as folder:
            screen.check(Path(folder) / "missing.log")
        self.assert_no_english(screen)


class TheGuardCarriesKeys(unittest.TestCase):
    """The reason a line is dirty is a key with its values; the English sentence stays as it was."""

    def test_a_field_written_in_the_clear(self):
        from core import log_guard

        with tempfile.TemporaryDirectory() as folder:
            problems = log_guard.verify(a_dirty_log(folder, {"event": "turn", "prompt": "hello"}))
        self.assertTrue(problems)
        first = problems[0]
        self.assertEqual(first["why"], "prompt was written in the clear")
        self.assertEqual(first["why_key"], "log_guard.in_the_clear")
        self.assertEqual(first["why_values"], {"field": "prompt"})

    def test_a_line_that_is_not_a_log_line(self):
        from core import log_guard

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.log"
            path.write_text("this is not json\n", encoding="utf-8")
            problems = log_guard.verify(path)
        self.assertEqual(problems[0]["why_key"], "log_guard.not_a_log_line")

    def test_a_missing_log_names_the_sentence_it_should_show(self):
        from core import log_guard

        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(log_guard.LogGuardError) as caught:
                log_guard.verify(Path(folder) / "missing.log")
        self.assertEqual(caught.exception.key, "log_check.refused_no_log")
        self.assertIn("there is no log at that path", str(caught.exception))


@NEEDS_QT
class TheEnglishLogCheckScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_screen("en")
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "CHECK A LOG FILE")
        self.assertEqual(screen._choose.text(), "CHOOSE A LOG FILE...")
        self.assertEqual(screen._verdict.accessibleName(), "Whether the log is clean")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.log"
            path.write_text('{"event": "update", "status": "ok"}\n', encoding="utf-8")
            screen.check(path)
        self.assertTrue(screen.verdict().startswith("Clean: every line went through the cleaner"))

    def test_the_english_reason_is_the_sentence_it_always_was(self):
        screen, patcher = a_screen("en")
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_dirty_log(folder, {"event": "turn", "prompt": "hello"}))
        self.assertEqual(screen.detail(), "line 1: prompt was written in the clear")


if __name__ == "__main__":
    unittest.main()
