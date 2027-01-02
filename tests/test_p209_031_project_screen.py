"""A project gets a folder of its own from the screen, and closing one keeps everything.

core.project_workspace could make a folder per project, refuse overlapping folders, keep a path
inside its project and move a closed project into old/ - and no screen could reach any of it, so the
matrix row stayed open on the wiring. This is that wiring, in the workspace screen where a project
belongs.

The rules the module already had are the rules the screen keeps: a refused id creates nothing, and
closing a project moves its folder instead of deleting it.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import project_workspace

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; workspace-screen installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class ProjectsFromTheScreen(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.workspace_screen import WorkspaceScreen
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.screen = WorkspaceScreen(
            workspace=_StubWorkspace(), projects=project_workspace.Workspaces(base / "projects"))

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def test_a_new_project_appears_in_the_list_with_a_folder_of_its_own(self):
        result = self.screen.new_project("Ghonimy Fight", "ghonimy-fight")

        self.assertTrue(result["ok"], result)
        self.assertTrue(Path(result["root"]).is_dir(), "the project has no folder")
        self.assertEqual(self.screen._project_list.count(), 1)
        self.assertIn("ghonimy-fight", self.screen._project_list.item(0).text())

    def test_an_id_that_is_not_a_slug_is_refused_and_creates_nothing(self):
        result = self.screen.new_project("Bad", "Not A Slug!")

        self.assertFalse(result["ok"])
        self.assertIn("not created", self.screen.detail().lower())
        self.assertEqual(self.screen._project_list.count(), 0)

    def test_closing_a_project_moves_its_folder_and_deletes_nothing(self):
        made = self.screen.new_project("Ghonimy Fight", "ghonimy-fight")
        root = Path(made["root"])
        (root / "notes.txt").write_text("keep me", encoding="utf-8")
        self.screen._project_list.setCurrentRow(0)

        result = self.screen.archive_selected_project()

        self.assertTrue(result["ok"], result)
        self.assertFalse(root.is_dir(), "the folder stayed where it was")
        moved = Path(result["root"])
        self.assertTrue(moved.is_dir(), "the folder was deleted instead of moved")
        self.assertEqual((moved / "notes.txt").read_text(encoding="utf-8"), "keep me")
        self.assertIn("old", str(moved).replace("\\", "/").lower())
        self.assertIn("closed", self.screen._project_list.item(0).text())

    def test_closing_with_nothing_selected_says_so_instead_of_guessing(self):
        result = self.screen.archive_selected_project()

        self.assertFalse(result["ok"])
        self.assertIn("pick a project", self.screen.detail().lower())

    def test_the_screen_lists_projects_that_were_made_before_it_opened(self):
        base = Path(self.tmp.name) / "existing"
        store = project_workspace.Workspaces(base)
        store.create("one", "One")
        store.create("two", "Two")

        from gui.workspace_screen import WorkspaceScreen

        screen = WorkspaceScreen(workspace=_StubWorkspace(), projects=store)
        count = screen._project_list.count()
        screen.close()

        self.assertEqual(count, 2)


class _StubWorkspace:
    """The files half of the screen, so this suite only measures the projects half."""

    def listing(self):
        return []

    def search(self, query):
        return []

    def remove(self, name):
        raise AssertionError("the projects tests never remove a file")


if __name__ == "__main__":
    unittest.main()
