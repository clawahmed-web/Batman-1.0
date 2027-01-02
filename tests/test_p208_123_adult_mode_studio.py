"""P208.123: the studio screen shows only mode data, and one turn goes through the engine."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import (
    adult_mode,
    adult_mode_characters as characters,
    adult_mode_provider as provider,
    adult_mode_story as story,
    adult_mode_world as worlds,
)

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class StudioTests(unittest.TestCase):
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

    def _studio(self, backend=None):
        from gui.adult_mode_studio import AdultModeStudio
        return AdultModeStudio(backend=backend, profile_id=PROFILE)

    def _check_first_character(self, studio):
        from PyQt6.QtCore import Qt
        studio._cast.item(0).setCheckState(Qt.CheckState.Checked)

    def test_a_locked_mode_shows_the_lock_and_no_lists(self):
        adult_mode.lock()
        studio = self._studio()
        self.assertIsNotNone(studio._locked)
        self.assertIsNone(studio._worlds)
        self.assertIsNone(studio._cast)

    def test_an_unlocked_studio_lists_the_world_and_the_cast(self):
        studio = self._studio()
        self.assertEqual(studio._worlds.count(), 1)
        self.assertEqual(studio._cast.count(), 1)
        self.assertEqual(studio._cast.item(0).text(), "Mara")

    def test_the_studio_offers_the_four_modes(self):
        studio = self._studio()
        self.assertEqual(studio._mode.count(), 4)

    def test_a_turn_is_sent_through_the_engine_and_shown(self):
        studio = self._studio(backend=provider.FakeBackend(replies=("Then we wait.",)))
        self._check_first_character(studio)
        studio._turn.setPlainText("We leave now.")
        self.assertTrue(studio.send_turn())
        self.assertEqual(studio._log.toPlainText(), "Then we wait.")
        messages = story.load(studio._session_id).messages
        self.assertEqual(messages[0]["text"], "We leave now.")

    def test_a_turn_without_a_character_writes_nothing(self):
        studio = self._studio(backend=provider.FakeBackend())
        studio._turn.setPlainText("We leave now.")
        self.assertFalse(studio.send_turn())
        self.assertIn("character", studio._log.toPlainText().lower())
        self.assertEqual(studio._session_id, "")

    def test_a_failed_turn_is_reported_and_writes_nothing(self):
        studio = self._studio(backend=provider.FakeBackend(fail_with="engine stopped"))
        self._check_first_character(studio)
        studio._turn.setPlainText("We leave now.")
        self.assertFalse(studio.send_turn())
        self.assertIn("engine stopped", studio._log.toPlainText())
        self.assertEqual(story.load(studio._session_id).messages, ())

    def test_export_writes_a_file_and_reports_it(self):
        studio = self._studio(backend=provider.FakeBackend(replies=("Then we wait.",)))
        self._check_first_character(studio)
        studio._turn.setPlainText("We leave now.")
        studio.send_turn()
        path = studio.export_story()
        self.assertTrue(Path(path).is_file())
        self.assertIn(path, studio._log.toPlainText())

    def test_the_screen_title_comes_from_the_catalog(self):
        from core.i18n import t
        self.assertEqual(self._studio().windowTitle(), t("adult_mode.studio_title"))


if __name__ == "__main__":
    unittest.main()
