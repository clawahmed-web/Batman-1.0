"""The workspace screen in Arabic: its own words, the projects part, and what it says after an action.

The screen showed English in an Arabic interface - the projects heading, both new-project fields,
the buttons, and every sentence after creating or closing a project. These tests hold it to the
sentence table: what it shows before anything happens, and what it says afterwards.
"""
from __future__ import annotations

import importlib.util
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def make_screen(language: str):
    """A screen, with the interface language kept in place for the whole test - the sentences
    after an action are looked up when the action happens, not when the screen is built."""
    from core import multimodal, project_workspace
    from gui.workspace_screen import WorkspaceScreen

    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    place = Path(tempfile.mkdtemp())
    workspace = multimodal.Workspace(place / "workspace")
    projects = project_workspace.Workspaces(place / "projects")
    screen = WorkspaceScreen(workspace=workspace, projects=projects)
    return screen, projects, patcher


@NEEDS_QT
class TheWorkspaceSpeaksArabic(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.screen, self.projects, patcher = make_screen("ar")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_heading_says_the_workspace_is_empty_in_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.headline()), self.screen.headline())

    def test_the_projects_heading_is_arabic(self):
        from PyQt6.QtWidgets import QLabel

        words = " | ".join(label.text() for label in self.screen.findChildren(QLabel))
        self.assertIn("المشاريع", words)

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_new_project_fields_are_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._project_name.placeholderText()))
        self.assertTrue(_ARABIC.search(self.screen._project_id.placeholderText()))

    def test_creating_a_project_is_said_in_arabic(self):
        self.screen.new_project("مشروع تجريبي", "demo")
        said = self.screen.detail()
        # The project's own name is Arabic, so finding Arabic in the sentence proves nothing:
        # the screen's own words have to be the Arabic ones, and the English ones gone.
        self.assertIn("اتعمل", said)
        self.assertNotIn("Created", said)

    def test_closing_without_a_selection_is_said_in_arabic(self):
        self.screen.archive_selected_project()
        self.assertEqual(self.screen.detail(), "اختار مشروع الأول.")

    def test_a_project_that_cannot_be_created_is_said_in_arabic(self):
        self.screen.new_project("", "Bad Id")
        said = self.screen.detail()
        self.assertTrue(_ARABIC.search(said), said)

    def test_closing_a_project_is_said_in_arabic_and_says_nothing_was_deleted(self):
        self.screen.new_project("مشروع", "one")
        self.screen.refresh_projects()
        self.screen._project_list.setCurrentRow(0)
        self.screen.archive_selected_project()
        said = self.screen.detail()
        self.assertIn("اتقفل", said)
        self.assertNotIn("Closed", said)
        self.assertIn("old", said)


@NEEDS_QT
class TheEnglishWorkspaceIsUnchanged(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.screen, self.projects, patcher = make_screen("en")
        self.addCleanup(patcher.stop)
        self.addCleanup(self.screen.close)

    def test_the_english_heading_is_the_one_it_had(self):
        self.assertEqual(self.screen.headline(), "Nothing has been dropped here yet.")

    def test_closing_without_a_selection_still_says_pick_a_project(self):
        self.screen.archive_selected_project()
        self.assertEqual(self.screen.detail(), "Pick a project first.")


if __name__ == "__main__":
    unittest.main()
