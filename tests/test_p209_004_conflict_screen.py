"""conflict_manager reaches a screen, and the screen shows the contradiction it found.

Ahmed's rule of 31 Dec: nothing counts as done until the interface reaches it. These tests are that
"reaches it" for the second unwired module: the SETUP drawer has the button, the screen reads the
assistants' instructions, and a pair that says opposite things appears as a question.
"""
from __future__ import annotations

import importlib.util
import unittest
from unittest import mock

from core import conflict_manager

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; conflict-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class InstructionSplitTests(unittest.TestCase):
    def test_one_instruction_per_line(self):
        from gui.conflict_screen import instruction_lines

        self.assertEqual(instruction_lines("be brief\nstay formal"), ["be brief", "stay formal"])

    def test_a_sentence_inside_a_line_is_its_own_instruction(self):
        from gui.conflict_screen import instruction_lines

        self.assertEqual(instruction_lines("Be brief. Always explain. لا تكتب كثيرا"),
                         ["Be brief.", "Always explain.", "لا تكتب كثيرا"])

    def test_empty_text_has_no_instructions(self):
        from gui.conflict_screen import instruction_lines

        self.assertEqual(instruction_lines(""), [])
        self.assertEqual(instruction_lines(None), [])


@NEEDS_QT
class ProfileTests(unittest.TestCase):
    class Profile:
        def __init__(self, name, persona):
            self.display_name = name
            self.persona = persona
            self.persona_ref = ""
            self.id = name.lower()

    def test_a_contradiction_in_one_assistant_is_found(self):
        from gui.conflict_screen import conflicts_for

        found = conflicts_for([self.Profile("ALFRED", "Always answer briefly.\nNever answer briefly.")])
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][0], "ALFRED")

    def test_agreeing_instructions_are_not_reported(self):
        from gui.conflict_screen import conflicts_for

        self.assertEqual(conflicts_for([self.Profile("ALFRED", "Be brief.\nBe clear.")]), [])

    def test_a_broken_profile_does_not_stop_the_others(self):
        from gui.conflict_screen import conflicts_for

        class Broken:
            display_name = "BROKEN"
            id = "broken"

            @property
            def persona(self):
                raise RuntimeError("unreadable")

        found = conflicts_for([Broken(), self.Profile("EDITH", "Always speak.\nNever speak.")])
        self.assertEqual([row[0] for row in found], ["EDITH"])


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    class Profile:
        def __init__(self, name, persona):
            self.display_name = name
            self.persona = persona
            self.persona_ref = ""
            self.id = name.lower()

    def screen(self, profiles):
        from gui.conflict_screen import ConflictScreen

        qt_app()
        return ConflictScreen(profiles=profiles)

    def test_the_screen_shows_the_pair(self):
        screen = self.screen([self.Profile("ALFRED", "Always answer briefly.\nNever answer briefly.")])
        self.assertIn("Always answer briefly.", screen.rows_text())
        self.assertIn("Never answer briefly.", screen.rows_text())
        self.assertIn("1", screen.summary_text())
        screen.close()

    def test_a_clean_set_says_so(self):
        screen = self.screen([self.Profile("ALFRED", "Be brief.")])
        self.assertEqual(screen.rows_text(), "")
        self.assertTrue(screen.summary_text())
        screen.close()


@NEEDS_QT
class ReachableTests(unittest.TestCase):
    """The SETUP drawer has the button, and the opener it is wired to really builds the screen."""

    def test_the_setup_drawer_offers_the_button(self):
        import inspect

        qt_app()
        from gui import window as window_module

        source = inspect.getsource(window_module.MainWindow._build_quick_drawer)
        self.assertIn("CHECK MY INSTRUCTIONS", source)
        self.assertIn("self._open_conflicts", source)

    def test_the_opener_builds_the_screen(self):
        from PyQt6.QtWidgets import QWidget
        from gui import window as window_module

        qt_app()

        class Log:
            def __init__(self):
                self.lines = []

            def append_log(self, text):
                self.lines.append(text)

        class Stub(QWidget):
            def __init__(self):
                super().__init__()
                self._log = Log()
                self._conflict_screen = None

        stub = Stub()
        window_module.MainWindow._open_conflicts(stub)
        self.assertIsNotNone(stub._conflict_screen)
        self.assertTrue(stub._conflict_screen.summary_text())
        stub._conflict_screen.close()
        stub.close()
