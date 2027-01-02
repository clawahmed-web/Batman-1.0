"""P208.127: the world builder writes through the world rules and shows the lock."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_world as worlds

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class WorldBuilderTests(unittest.TestCase):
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

    def _builder(self):
        from gui.adult_mode_world_builder import AdultModeWorldBuilder
        return AdultModeWorldBuilder(profile_id=PROFILE)

    def _fill(self, builder, **overrides):
        values = {
            "id": "salt-coast", "name": "The Salt Coast",
            "locations": "harbour\nlighthouse", "factions": "the guild",
            "laws": "no one sails at night", "timeline": "before the story | the harbour closed",
        }
        values.update(overrides)
        builder._id.setText(values["id"])
        builder._name.setText(values["name"])
        builder._locations.setPlainText(values["locations"])
        builder._factions.setPlainText(values["factions"])
        builder._laws.setPlainText(values["laws"])
        builder._timeline_box.setPlainText(values["timeline"])

    def test_a_locked_mode_shows_only_the_lock(self):
        adult_mode.lock()
        builder = self._builder()
        self.assertIsNotNone(builder._locked)
        self.assertIsNone(builder._existing)

    def test_a_filled_world_is_saved_and_listed(self):
        builder = self._builder()
        self._fill(builder)
        self.assertTrue(builder.save())
        self.assertEqual(builder._existing.count(), 1)
        saved = worlds.load("salt-coast")
        self.assertEqual(tuple(saved.locations), ("harbour", "lighthouse"))
        self.assertEqual(saved.timeline[0]["what"], "the harbour closed")

    def test_a_world_without_a_name_is_refused_with_a_message(self):
        builder = self._builder()
        self._fill(builder, name="  ")
        self.assertFalse(builder.save())
        self.assertIn("Not saved", builder._log.toPlainText())
        self.assertEqual(worlds.worlds(), [])

    def test_a_world_without_places_is_refused(self):
        builder = self._builder()
        self._fill(builder, locations="")
        self.assertFalse(builder.save())
        self.assertEqual(worlds.worlds(), [])

    def test_archiving_keeps_the_record(self):
        builder = self._builder()
        self._fill(builder)
        builder.save()
        self.assertTrue(builder.archive_current())
        self.assertEqual(builder._existing.count(), 0)
        self.assertTrue(worlds.load("salt-coast").archived)

    def test_archiving_with_no_worlds_does_nothing(self):
        builder = self._builder()
        self.assertFalse(builder.archive_current())

    def test_the_title_comes_from_the_catalog(self):
        from core.i18n import t
        self.assertEqual(self._builder().windowTitle(), t("adult_mode.world_title"))


if __name__ == "__main__":
    unittest.main()
