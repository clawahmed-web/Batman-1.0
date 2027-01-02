"""The assistant list shows every assistant, and it does not create one.

Creating an assistant already has one way in: the "+" in the window header opens the dialog with
the Persona preset and the saved Persona library. This screen is the view the header cannot give -
every name, every id, and the character each one carries - and these tests hold it to that: it
lists what the registry holds, it says why when the registry cannot be read, and it carries no
control that makes an assistant, so there is never a second, weaker way in.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import assistant_profiles

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; assistant-list installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


def registry(directory: str, extra=None) -> Path:
    path = Path(directory) / "batman_profiles.json"
    profiles = assistant_profiles.defaults()
    if extra is not None:
        profiles[extra.id] = extra
    assistant_profiles.save_profiles(path, profiles)
    return path


class TheAssistantListTests(unittest.TestCase):
    """What the list shows, and what it refuses to be."""

    @NEEDS_QT
    def test_it_lists_every_assistant_in_the_registry(self):
        qt_app()
        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            path = registry(tmp)
            screen = AssistantListScreen(registry_path=path)
            try:
                self.assertEqual(len(screen.assistants()), len(assistant_profiles.defaults()))
            finally:
                screen.close()

    @NEEDS_QT
    def test_every_row_carries_the_name_and_the_id(self):
        qt_app()
        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            screen = AssistantListScreen(registry_path=registry(tmp))
            try:
                for profile in assistant_profiles.defaults().values():
                    self.assertIn(f"{profile.display_name} · {profile.id}", screen.assistants())
            finally:
                screen.close()

    @NEEDS_QT
    def test_an_assistant_added_to_the_registry_appears_in_the_list(self):
        qt_app()
        from core.assistant_profiles import Profile
        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            extra = Profile("scout", "SCOUT", "Looks ahead and reports only what it can see.")
            screen = AssistantListScreen(registry_path=registry(tmp, extra))
            try:
                self.assertIn("SCOUT · scout", screen.assistants())
            finally:
                screen.close()

    @NEEDS_QT
    def test_the_selected_assistant_shows_the_character_it_speaks_in(self):
        qt_app()
        from core.assistant_profiles import Profile
        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            extra = Profile("scout", "SCOUT", "Looks ahead and reports only what it can see.")
            screen = AssistantListScreen(registry_path=registry(tmp, extra))
            try:
                screen._list.setCurrentRow(screen._list.count() - 1)
                self.assertIn("SCOUT (scout)", screen.detail())
                self.assertIn("Looks ahead", screen.detail())
            finally:
                screen.close()

    @NEEDS_QT
    def test_a_registry_that_cannot_be_read_says_so(self):
        qt_app()
        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "batman_profiles.json"
            path.write_text("{not json at all", encoding="utf-8")
            screen = AssistantListScreen(registry_path=path)
            try:
                self.assertEqual(screen.assistants(), [])
                self.assertIn("cannot be read", screen.detail())
            finally:
                screen.close()

    @NEEDS_QT
    def test_the_screen_has_no_control_that_makes_an_assistant(self):
        qt_app()
        from PyQt6.QtWidgets import QLineEdit, QPushButton

        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            screen = AssistantListScreen(registry_path=registry(tmp))
            try:
                self.assertEqual(screen.findChildren(QLineEdit), [],
                                 "this screen must not take input for a new assistant")
                labels = [(b.text() or "").upper() for b in screen.findChildren(QPushButton)]
                self.assertFalse([t for t in labels if "CREATE" in t or "MAKE" in t],
                                 "creating an assistant belongs to the header's dialog alone")
                self.assertFalse(screen.creates_anything())
            finally:
                screen.close()

    @NEEDS_QT
    def test_it_wears_the_dark_sheet(self):
        qt_app()
        from gui.assistant_list_screen import AssistantListScreen

        with tempfile.TemporaryDirectory() as tmp:
            screen = AssistantListScreen(registry_path=registry(tmp))
            try:
                self.assertTrue(screen.styleSheet().strip(),
                                "a screen with no sheet comes out white and reads as broken")
            finally:
                screen.close()
