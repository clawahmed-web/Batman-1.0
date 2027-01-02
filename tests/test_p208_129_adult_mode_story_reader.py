"""P208.129: the reader shows the story, marks it, branches it and exports it."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import (
    adult_mode,
    adult_mode_characters as characters,
    adult_mode_story as story,
    adult_mode_world as worlds,
)

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class StoryReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        try:
            from PyQt6.QtWidgets import QApplication
        except Exception:  # pragma: no cover - Qt is not installed here
            self.skipTest("PyQt6 is not installed")
        self.app = QApplication.instance() or QApplication(['batman-tests'])
        adult_mode.activate("correct horse battery", confirm_adult=True)
        worlds.save(worlds.World(id="salt-coast", name="The Salt Coast", profile_id=PROFILE,
                                 locations=("harbour",), laws=("no night sailing",)))
        characters.save(characters.Character(
            id="mara", name="Mara", age_years=31, role="cartographer", profile_id=PROFILE,
            traits=("patient",), motives=("leave",), speech_style="dry",
            knowledge_limits=("no ending",), relations={}))
        story.create(session_id="s-1", profile_id=PROFILE, world_id="salt-coast",
                     character_ids=("mara",), now=100.0)

    def _reader(self):
        from gui.adult_mode_story_reader import AdultModeStoryReader
        return AdultModeStoryReader(profile_id=PROFILE)

    def test_a_locked_mode_shows_only_the_lock(self):
        adult_mode.lock()
        reader = self._reader()
        self.assertIsNotNone(reader._locked)
        self.assertIsNone(reader._sessions)

    def test_the_sessions_are_listed(self):
        reader = self._reader()
        self.assertEqual(reader._sessions.count(), 1)
        self.assertEqual(reader._sessions.currentData(), "s-1")

    def test_an_empty_session_says_so(self):
        reader = self._reader()
        self.assertIn("nothing", reader._story.toPlainText().lower())

    def test_the_messages_are_shown_in_order(self):
        story.append("s-1", role="user", text="We leave at dawn.")
        story.append("s-1", role="character", text="Then I will pack.")
        reader = self._reader()
        reader.show_current()
        body = reader._story.toPlainText()
        self.assertLess(body.index("We leave at dawn."), body.index("Then I will pack."))

    def test_marking_without_a_label_is_refused(self):
        reader = self._reader()
        self.assertFalse(reader.mark())
        self.assertEqual(story.load("s-1").checkpoints, ())

    def test_a_mark_is_recorded(self):
        story.append("s-1", role="user", text="one")
        reader = self._reader()
        reader._label.setText("before the harbour")
        self.assertTrue(reader.mark())
        self.assertEqual(story.load("s-1").checkpoints[0]["label"], "before the harbour")

    def test_a_branch_keeps_the_original(self):
        story.append("s-1", role="user", text="one")
        story.checkpoint("s-1", "start")
        story.append("s-1", role="character", text="two")
        reader = self._reader()
        reader._label.setText("start")
        reader._branch_id.setText("s-1-b")
        self.assertTrue(reader.branch())
        self.assertEqual([m["text"] for m in story.load("s-1-b").messages], ["one"])
        self.assertEqual(len(story.load("s-1").messages), 2)
        self.assertEqual(reader._sessions.count(), 2)

    def test_a_branch_without_an_id_is_refused(self):
        story.append("s-1", role="user", text="one")
        story.checkpoint("s-1", "start")
        reader = self._reader()
        reader._label.setText("start")
        self.assertFalse(reader.branch())

    def test_export_writes_a_file(self):
        story.append("s-1", role="user", text="one")
        reader = self._reader()
        path = reader.export_current()
        self.assertTrue(Path(path).is_file())

    def test_the_title_comes_from_the_catalog(self):
        from core.i18n import t
        self.assertEqual(self._reader().windowTitle(), t("adult_mode.reader_title"))


if __name__ == "__main__":
    unittest.main()
