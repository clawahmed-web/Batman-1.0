"""The people screen: a door for a module that had none, doing only what the module allows.

`core.multi_user` was built and tested but unreachable. These tests hold the screen to the same
wall the module keeps: adding, switching and taking a person off go through the module, a refusal
is shown as its own sentence and writes nothing, and asking for another person's folder is
refused. They also check the screen is on the real window's drawer, because a screen nobody can
open is not wired.
"""
from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_FACE = Path(__file__).resolve().parent.parent / "app" / "core" / "face_model.obj"
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


@NEEDS_QT
class ScreenBase(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "users"
        from gui.people_screen import PeopleScreen

        self.screen = PeopleScreen(root=self.root)
        self.addCleanup(self.screen.close)
        self.screen.add_person("ahmed", "Ahmed")
        self.screen.add_person("mona", "Mona")

    def rows_text(self) -> str:
        from PyQt6.QtWidgets import QLabel

        return " | ".join(label.text() for label in self.screen.people_box.findChildren(QLabel))


class ListingTests(ScreenBase):
    def test_both_people_are_on_the_screen(self):
        shown = self.rows_text()
        self.assertIn("Ahmed", shown)
        self.assertIn("Mona", shown)

    def test_each_person_shows_their_own_folder(self):
        shown = self.rows_text()
        self.assertIn(str(self.root / "ahmed"), shown)
        self.assertIn(str(self.root / "mona"), shown)

    def test_the_fingerprint_is_the_one_the_module_computes(self):
        self.assertIn(self.screen.store.digest("ahmed")[:12], self.rows_text())

    def test_an_empty_machine_says_so(self):
        from gui.people_screen import PeopleScreen

        empty = PeopleScreen(root=Path(self.temp.name) / "nobody")
        self.addCleanup(empty.close)
        self.assertIn("No one has been added", empty.people_layout.itemAt(0).widget().text())


class AddingTests(ScreenBase):
    def test_adding_from_the_screen_writes_the_person(self):
        self.assertTrue(self.screen.add_person("sara", "Sara"))
        self.assertEqual([user.name for user in self.screen.store.list()],
                         ["Ahmed", "Mona", "Sara"])

    def test_a_bad_id_is_refused_and_nothing_is_written(self):
        self.assertFalse(self.screen.add_person("../escape", "Bad"))
        self.assertIn("Not added", self.screen.status.text())
        self.assertEqual(len(self.screen.store.list()), 2)
        self.assertFalse((Path(self.temp.name) / "escape").exists())

    def test_a_name_that_is_blank_is_refused(self):
        self.assertFalse(self.screen.add_person("sara", "   "))
        self.assertIn("Not added", self.screen.status.text())


class SwitchingTests(ScreenBase):
    def test_switching_from_the_screen_sets_the_person_in_use(self):
        self.assertTrue(self.screen.switch_to("mona"))
        self.assertEqual(self.screen.store.current().id, "mona")
        self.assertIn("Mona", self.screen.current_label.text())

    def test_switching_to_someone_who_is_not_here_is_refused(self):
        self.assertFalse(self.screen.switch_to("nobody"))
        self.assertIn("Not switched", self.screen.status.text())
        self.assertIsNone(self.screen.store.current())

    def test_the_person_in_use_is_marked_on_their_row(self):
        self.screen.switch_to("mona")
        self.assertIn("the one in use", self.rows_text())


class TakingOffTests(ScreenBase):
    def test_taking_a_person_off_keeps_their_folder_in_old(self):
        self.assertTrue(self.screen.remove_person("mona"))
        self.assertFalse((self.root / "mona").exists())
        kept = list((self.root / "old").iterdir())
        self.assertEqual(len(kept), 1)
        self.assertIn("mona", kept[0].name)
        self.assertIn("kept in", self.screen.status.text())

    def test_taking_off_the_person_in_use_clears_the_marker(self):
        self.screen.switch_to("mona")
        self.screen.remove_person("mona")
        self.assertIsNone(self.screen.store.current())


class WallTests(ScreenBase):
    def test_asking_for_someone_elses_folder_is_refused(self):
        answer = self.screen.wall_check("ahmed")
        self.assertIn("Refused", answer)
        self.assertIn("belongs to someone else", answer)

    def test_with_one_person_the_screen_says_there_is_nobody_to_check(self):
        self.screen.remove_person("mona")
        self.assertIn("nobody else", self.screen.wall_check("ahmed"))

    def test_working_as_one_person_leaves_the_other_untouched(self):
        before = self.screen.store.digest("mona")
        self.screen.store.path_for("ahmed", "sessions", "one.json").write_text("x", encoding="utf-8")
        self.assertEqual(self.screen.store.digest("mona"), before)


@NEEDS_QT
class WiredTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QPushButton

        qt_app()
        from gui.window import MainWindow

        cls.window = MainWindow(str(_FACE))
        cls.window.setGeometry(0, 0, 1280, 720)
        cls.window.show()
        qt_app().processEvents()
        cls.window._toggle_drawer(True)
        qt_app().processEvents()
        cls.buttons = [button.text().upper()
                       for button in cls.window.centralWidget().findChildren(QPushButton)]

    @classmethod
    def tearDownClass(cls):
        cls.window.close()

    def test_the_drawer_offers_the_people_screen(self):
        self.assertTrue(any("PEOPLE" in text for text in self.buttons),
                        "the drawer has no way into the people screen")

    def test_the_button_opens_the_real_screen(self):
        self.window._open_people()
        screen = self.window._people_screen
        self.assertIsNotNone(screen)
        self.assertEqual(screen.windowTitle(), "People on this machine")


if __name__ == "__main__":
    unittest.main()
