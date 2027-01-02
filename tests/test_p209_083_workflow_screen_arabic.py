"""The workflow screen in Arabic: the title, the heading, the three buttons with their descriptions,
and what it says when a file cannot be opened.

The step lines come from core.workflow_model.describe, which still writes them in English; this
suite holds the screen's own voice to Arabic and leaves the model's lines as the model wrote them.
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
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; workflow-screen installs it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON", "CLOSE"}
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


def a_workflow():
    return {
        "id": "morning",
        "name": "Morning brief",
        "trigger": {"kind": "schedule"},
        "steps": [
            {"kind": "delay", "seconds": 30},
            {"kind": "action", "tool": "background_tasks"},
        ],
    }


def a_file(place: Path) -> Path:
    """A file the model itself wrote, so it carries the digest a saved workflow has."""
    from core import workflow_model

    return Path(workflow_model.export(a_workflow(), place / "morning.json"))


def a_screen(language="ar", path=None):
    from gui.workflow_screen import WorkflowScreen

    qt_app()
    place = Path(tempfile.mkdtemp())
    chosen = path if path is not None else a_file(place)
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return WorkflowScreen(path=str(chosen)), place, patcher


@NEEDS_QT
class TheWorkflowScreenSpeaksArabic(unittest.TestCase):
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

    def test_every_accessible_name_and_description_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        said = []
        for widget in self.screen.findChildren(QWidget):
            said += [widget.accessibleName(), widget.accessibleDescription()]
        missing = [text for text in said if text and not _ARABIC.search(text)]
        self.assertEqual(missing, [])

    def test_the_heading_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._name.text()), self.screen._name.text())

    def test_the_steps_are_still_shown(self):
        self.assertTrue(self.screen._body.toPlainText().strip())
        self.assertTrue(self.screen._export_btn.isEnabled())

    def test_a_file_that_cannot_be_opened_is_explained_in_arabic(self):
        broken = Path(tempfile.mkdtemp()) / "broken.json"
        broken.write_text(json.dumps({"format": "something-else"}), encoding="utf-8")
        screen, place, patcher = a_screen(path=broken)
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.addCleanup(lambda: shutil.rmtree(place, ignore_errors=True))
        self.assertTrue(_ARABIC.search(screen._name.text()), screen._name.text())

    def test_the_screen_says_nothing_in_english_of_its_own(self):
        from PyQt6.QtWidgets import QLabel, QPushButton

        said = [self.screen.windowTitle(), self.screen._name.text(), self.screen._note.text()]
        said += [label.text() for label in self.screen.findChildren(QLabel) if label.text()]
        said += [button.text() for button in self.screen.findChildren(QPushButton) if button.text()]
        for text in said:
            self.assertEqual(english_sentences(text), [], f"this is English: {text!r}")

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheEnglishWorkflowScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, place, patcher = a_screen("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self.addCleanup(lambda: shutil.rmtree(place, ignore_errors=True))
        self.assertEqual(screen.windowTitle(), "Workflows")
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in screen.findChildren(QPushButton)]
        self.assertIn("CLOSE", words)
        self.assertIn("OPEN A WORKFLOW FILE…", words)
        self.assertIn("EXPORT THIS WORKFLOW…", words)
        self.assertEqual(screen._body.accessibleName(), "Workflow steps")
