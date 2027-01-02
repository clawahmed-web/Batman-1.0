"""P208.128: the character creator keeps every character an adult."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_characters as characters

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class CharacterCreatorTests(unittest.TestCase):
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

    def _screen(self):
        from gui.adult_mode_character_creator import AdultModeCharacterCreator
        return AdultModeCharacterCreator(profile_id=PROFILE)

    def _fill(self, screen, **overrides):
        values = {"id": "mara", "name": "Mara", "age": "31", "role": "cartographer",
                  "speech": "short, dry", "traits": "patient\ncurious",
                  "motives": "find the lost coast", "limits": "does not know the ending",
                  "relations": "ilyas: old friend", "arc": "learns to trust the crew"}
        values.update(overrides)
        screen._id.setText(values["id"])
        screen._name.setText(values["name"])
        screen._age.setText(values["age"])
        screen._role.setText(values["role"])
        screen._speech.setText(values["speech"])
        screen._traits.setPlainText(values["traits"])
        screen._motives.setPlainText(values["motives"])
        screen._limits.setPlainText(values["limits"])
        screen._relations.setPlainText(values["relations"])
        screen._arc.setText(values["arc"])

    def test_a_locked_mode_shows_only_the_lock(self):
        adult_mode.lock()
        screen = self._screen()
        self.assertIsNotNone(screen._locked)
        self.assertIsNone(screen._existing)

    def test_a_filled_character_is_saved_and_listed(self):
        screen = self._screen()
        self._fill(screen)
        self.assertTrue(screen.save())
        self.assertEqual(screen._existing.count(), 1)
        saved = characters.load("mara")
        self.assertEqual(saved.age_years, 31)
        self.assertEqual(dict(saved.relations), {"ilyas": "old friend"})
        self.assertEqual(tuple(saved.traits), ("patient", "curious"))

    def test_a_character_under_eighteen_is_refused(self):
        screen = self._screen()
        self._fill(screen, age="17")
        self.assertFalse(screen.save())
        self.assertIn("Not saved", screen._log.toPlainText())
        self.assertEqual(characters.characters(), [])

    def test_an_age_that_is_not_a_number_is_refused(self):
        screen = self._screen()
        self._fill(screen, age="thirty")
        self.assertFalse(screen.save())
        self.assertEqual(characters.characters(), [])

    def test_missing_traits_are_refused(self):
        screen = self._screen()
        self._fill(screen, traits="")
        self.assertFalse(screen.save())
        self.assertEqual(characters.characters(), [])

    def test_archiving_keeps_the_record(self):
        screen = self._screen()
        self._fill(screen)
        screen.save()
        self.assertTrue(screen.archive_current())
        self.assertEqual(screen._existing.count(), 0)
        self.assertTrue(characters.load("mara").archived)

    def test_the_title_comes_from_the_catalog(self):
        from core.i18n import t
        self.assertEqual(self._screen().windowTitle(), t("adult_mode.character_title"))


if __name__ == "__main__":
    unittest.main()
