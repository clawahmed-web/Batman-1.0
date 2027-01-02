"""The private space screen: it shows the state, the cast, the sessions, the memories, and where
the data goes - and while the mode is locked it shows the lock and nothing else.

The screen is wiring, so the tests hold the wiring: the lists are the ones the caller passed, the
data direction says what the caller said, the buttons call what they were given, and a locked
screen lists nothing.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication

from core import adult_mode
from gui.adult_mode_space import AdultModeSpace

PASSWORD = "correct horse battery"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class SpaceScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def unlock(self):
        adult_mode.activate(PASSWORD, confirm_adult=True)

    def screen(self, **kwargs):
        values = {"characters": ["Mira", "Sam"], "worlds": ["The Harbour"],
                  "sessions": ["the night", "the morning"],
                  "memories": [{"scope": "canon", "text": "the harbour closed"},
                               {"scope": "inference", "text": "he is afraid of water"}]}
        values.update(kwargs)
        widget = AdultModeSpace(**values)
        self.addCleanup(widget.deleteLater)
        return widget

    def test_a_locked_mode_shows_the_lock_and_no_lists(self):
        widget = self.screen()
        self.assertEqual(widget.lists(), {})
        self.assertEqual(widget.state(), "")
        self.assertIsNotNone(widget._lock_label)
        self.assertIn("locked", widget._lock_label.text().lower())

    def test_an_open_mode_shows_the_state(self):
        self.unlock()
        widget = self.screen()
        self.assertTrue(widget.state())

    def test_the_cast_and_the_worlds_are_the_ones_given(self):
        self.unlock()
        widget = self.screen()
        self.assertEqual(widget.lists()["characters"], ["Mira", "Sam"])
        self.assertEqual(widget.lists()["worlds"], ["The Harbour"])

    def test_the_sessions_of_this_space_are_listed(self):
        self.unlock()
        widget = self.screen()
        self.assertEqual(widget.lists()["sessions"], ["the night", "the morning"])

    def test_every_memory_is_shown_with_its_scope(self):
        self.unlock()
        widget = self.screen()
        rows = widget.lists()["memories"]
        self.assertEqual(len(rows), 2)
        self.assertIn("canon", rows[0])
        self.assertIn("inference", rows[1])

    def test_where_the_data_goes_is_said(self):
        self.unlock()
        self.assertIn("machine", self.screen(local=True).direction())
        self.assertIn("leaves", self.screen(local=False).direction())

    def test_the_lock_button_calls_what_it_was_given(self):
        self.unlock()
        called = []
        widget = self.screen(on_lock=lambda: called.append("lock"))
        widget._buttons[0].click()
        self.assertEqual(called, ["lock"])

    def test_the_leave_button_calls_what_it_was_given(self):
        self.unlock()
        called = []
        widget = self.screen(on_leave=lambda: called.append("leave"))
        widget._buttons[1].click()
        self.assertEqual(called, ["leave"])

    def test_a_button_with_nothing_wired_does_nothing(self):
        self.unlock()
        widget = self.screen()
        widget._buttons[0].click()
        widget._buttons[1].click()


if __name__ == "__main__":
    unittest.main()


class MenuTests(unittest.TestCase):
    """The screen is in the mode's own menu, so it can be opened and not only imported."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def test_the_space_screen_is_offered_by_the_menu(self):
        from gui.adult_mode_screens import adult_mode_screens

        screens = (Path(__file__).resolve().parents[1] / "app" / "gui"
                   / "adult_mode_screens.py").read_text(encoding="utf-8")
        self.assertIn("from gui.adult_mode_space import AdultModeSpace", screens)
        self.assertTrue(callable(adult_mode_screens))

    def test_the_body_screen_is_offered_too(self):
        screens = (Path(__file__).resolve().parents[1] / "app" / "gui"
                   / "adult_mode_screens.py").read_text(encoding="utf-8")
        self.assertIn("from gui.adult_mode_body import AdultModeBody", screens)

    def test_every_screen_in_the_menu_opens(self):
        # a screen that raises here would break the whole menu on the person's machine
        from gui.adult_mode_screens import adult_mode_screens

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        with patch("core.paths.config_dir", return_value=Path(self.temp.name)):
            adult_mode.activate(PASSWORD, confirm_adult=True)
            opened = []
            for label, opener in adult_mode_screens():
                dialog = opener(None)
                self.addCleanup(dialog.deleteLater)
                opened.append(label)
            self.assertGreaterEqual(len(opened), 7)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ToolsPanelTests(unittest.TestCase):
    """The tools of the session, on the screen: off until the person opens one."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        # the patch stays on for the whole test: the screen asks the mode whether it is
        # unlocked while it is being built, so a patch that ends before that reads another folder
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate(PASSWORD, confirm_adult=True)
        from core import private_tools

        self.toolbox = private_tools.Toolbox(session="night-1")
        self.widget = AdultModeSpace(toolbox=self.toolbox)
        self.addCleanup(self.widget.deleteLater)

    def test_the_panel_says_no_tool_is_open(self):
        self.assertIn("No tool is open", self.widget.tools_state())

    def test_the_person_opens_one_tool_from_the_screen(self):
        self.widget._tool_name.setText("file_read")
        self.widget._tool_scope.setText("exports")
        self.assertTrue(self.widget.open_tool())
        self.assertIn("file_read", self.widget.tools_state())

    def test_the_audit_on_the_screen_shows_what_was_opened(self):
        self.widget._tool_name.setText("file_read")
        self.widget._tool_scope.setText("exports")
        self.widget.open_tool()
        self.assertIn("file_read", self.widget.tools_log())

    def test_an_empty_scope_does_not_open_anything(self):
        self.widget._tool_name.setText("file_read")
        self.widget._tool_scope.setText("  ")
        self.assertFalse(self.widget.open_tool())
        self.assertEqual(self.toolbox.available(), ())
        self.assertIn("scope", self.widget.tools_state())

    def test_a_screen_with_no_toolbox_has_no_panel(self):
        plain = AdultModeSpace()
        self.addCleanup(plain.deleteLater)
        self.assertEqual(plain.tools_state(), "")


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class MemoryPanelTests(unittest.TestCase):
    """With a profile, the screen shows the memories the memory module holds - not a prepared list."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate(PASSWORD, confirm_adult=True)
        from core import adult_mode_memory as memory

        memory.add(memory.MemoryItem(id="fact-one", layer="canon", text="the harbour closed",
                                     source="the story", profile_id="p1",
                                     created_at=1_800_000_000.0))
        memory.add(memory.MemoryItem(id="guess-one", layer="inference", text="he fears water",
                                     source="the story", profile_id="p1",
                                     created_at=1_800_000_001.0))

    def screen(self, **kwargs):
        widget = AdultModeSpace(profile_id="p1", **kwargs)
        self.addCleanup(widget.deleteLater)
        return widget

    def test_the_memories_come_from_the_memory_module(self):
        rows = self.screen().lists()["memories"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(any("canon" in row for row in rows))
        self.assertTrue(any("inference" in row for row in rows))

    def test_the_screen_shows_how_many_are_in_each_scope(self):
        widget = self.screen()
        labels = [child.text() for child in widget.findChildren(type(widget._state))
                  if hasattr(child, "text")]
        self.assertTrue(any("canon: 1" in text for text in labels))

    def test_a_prepared_list_is_still_used_when_there_is_no_profile(self):
        widget = AdultModeSpace(memories=[{"scope": "canon", "text": "passed in"}])
        self.addCleanup(widget.deleteLater)
        self.assertEqual(len(widget.lists()["memories"]), 1)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class MemoryButtonsTests(unittest.TestCase):
    """The buttons on the screen go through the memory module, and the screen shows the result."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate(PASSWORD, confirm_adult=True)
        from core import adult_mode_memory as memory

        memory.add(memory.MemoryItem(id="fact-one", layer="canon", text="the harbour closed",
                                     source="the story", profile_id="p1",
                                     created_at=1_800_000_000.0))
        memory.add(memory.MemoryItem(id="guess-one", layer="inference", text="he fears water",
                                     source="the story", profile_id="p1",
                                     created_at=1_800_000_001.0))
        self.widget = AdultModeSpace(profile_id="p1")
        self.addCleanup(self.widget.deleteLater)

    def select(self, index=0):
        self.widget._lists["memories"].setCurrentRow(index)

    def test_pinning_moves_the_memory_to_the_top(self):
        self.select(1)                     # the inference one
        self.assertTrue(self.widget.pin_memory())
        self.assertIn("inference", self.widget.lists()["memories"][0])

    def test_correcting_a_memory_shows_the_correction(self):
        self.select(0)
        self.widget._memory_edit.setText("the harbour closed at dawn")
        self.assertTrue(self.widget.edit_memory())
        self.assertIn("dawn", self.widget.lists()["memories"][0])

    def test_deleting_takes_it_off_the_screen(self):
        self.select(0)
        self.assertTrue(self.widget.delete_memory())
        self.assertEqual(len(self.widget.lists()["memories"]), 1)

    def test_putting_back_a_deleted_memory_returns_it(self):
        self.select(0)
        self.widget.delete_memory()
        from core import memory_view

        memory_view.restore("fact-one", profile_id="p1")
        self.widget._refresh_memories()
        self.assertEqual(len(self.widget.lists()["memories"]), 2)

    def test_a_correction_with_no_text_does_nothing(self):
        self.select(0)
        self.widget._memory_edit.setText("   ")
        self.assertFalse(self.widget.edit_memory())

    def test_nothing_selected_does_nothing(self):
        self.assertFalse(self.widget.pin_memory())
        self.assertFalse(self.widget.delete_memory())


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ExportTests(unittest.TestCase):
    """Exporting leaves the app, so nothing is written until the phrase is typed."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate(PASSWORD, confirm_adult=True)
        from core import adult_mode_memory as memory

        memory.add(memory.MemoryItem(id="fact-one", layer="canon", text="the harbour closed",
                                     source="the story", profile_id="p1",
                                     created_at=1_800_000_000.0))
        self.folder = Path(self.temp.name) / "out"
        self.widget = AdultModeSpace(profile_id="p1", export_folder=self.folder)
        self.addCleanup(self.widget.deleteLater)

    def test_nothing_is_written_without_the_phrase(self):
        self.widget._export_phrase.setText("")
        self.assertFalse(self.widget.export_memories())
        self.assertFalse((self.folder / "memories.json").exists())
        self.assertIn("Not exported", self.widget.export_state())

    def test_the_wrong_phrase_writes_nothing(self):
        self.widget._export_phrase.setText("please")
        self.assertFalse(self.widget.export_memories())
        self.assertFalse((self.folder / "memories.json").exists())

    def test_the_phrase_writes_the_file(self):
        from core import sensitive_action

        self.widget._export_phrase.setText(sensitive_action.PHRASE)
        self.assertTrue(self.widget.export_memories())
        written = self.folder / "memories.json"
        self.assertTrue(written.is_file())
        self.assertIn("the harbour closed", written.read_text(encoding="utf-8"))

    def test_the_screen_says_where_it_went(self):
        from core import sensitive_action

        self.widget._export_phrase.setText(sensitive_action.PHRASE)
        self.widget.export_memories()
        self.assertIn("memories.json", self.widget.export_state())

    def test_a_screen_with_no_export_folder_has_no_export_row(self):
        plain = AdultModeSpace(profile_id="p1")
        self.addCleanup(plain.deleteLater)
        self.assertFalse(plain.export_memories())
