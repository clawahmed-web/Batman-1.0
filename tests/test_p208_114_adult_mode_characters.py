"""P208.114: characters are adult by construction and are archived, never deleted."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_characters as characters, adult_mode_storage as storage

BASE = dict(
    id="mara",
    name="Mara",
    age_years=31,
    role="the cartographer",
    profile_id="explicit-jarvis",
    traits=("patient", "curious"),
    motives=("find the lost coast",),
    speech_style="short sentences, dry humour",
    knowledge_limits=("does not know the ending",),
    relations={"ilyas": "old friend"},
    arc="learns to trust the crew",
)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def _character(self, **overrides):
        values = dict(BASE)
        values.update(overrides)
        return characters.Character(**values)

    def test_a_complete_adult_character_is_accepted(self):
        self.assertEqual(self._character().age_years, 31)

    def test_a_character_under_eighteen_is_refused(self):
        with self.assertRaises(characters.CharacterError):
            self._character(age_years=17)

    def test_eighteen_is_allowed(self):
        self.assertEqual(self._character(age_years=18).age_years, 18)

    def test_the_age_must_be_a_number_of_years(self):
        with self.assertRaises(characters.CharacterError):
            self._character(age_years="31")
        with self.assertRaises(characters.CharacterError):
            self._character(age_years=True)

    def test_a_character_needs_its_traits_and_limits(self):
        with self.assertRaises(characters.CharacterError):
            self._character(traits=())
        with self.assertRaises(characters.CharacterError):
            self._character(knowledge_limits=())

    def test_a_character_needs_a_name_and_a_role(self):
        with self.assertRaises(characters.CharacterError):
            self._character(name="  ")
        with self.assertRaises(characters.CharacterError):
            self._character(role="")

    def test_a_saved_character_loads_back_unchanged(self):
        saved = self._character()
        characters.save(saved)
        loaded = characters.load("mara")
        self.assertEqual(loaded.name, "Mara")
        self.assertEqual(tuple(loaded.traits), ("patient", "curious"))
        self.assertEqual(dict(loaded.relations), {"ilyas": "old friend"})

    def test_saving_again_updates_the_same_character(self):
        characters.save(self._character())
        characters.save(self._character(arc="learns to lead"))
        self.assertEqual(characters.load("mara").arc, "learns to lead")
        self.assertEqual(len(characters.characters()), 1)

    def test_the_list_is_sorted_by_name(self):
        characters.save(self._character())
        characters.save(self._character(id="ilyas", name="Ilyas"))
        self.assertEqual([row.name for row in characters.characters()], ["Ilyas", "Mara"])

    def test_archiving_keeps_the_record(self):
        characters.save(self._character())
        characters.archive("mara")
        self.assertEqual(characters.characters(), [])
        self.assertTrue(characters.load("mara").archived)
        self.assertEqual(len(characters.characters(include_archived=True)), 1)

    def test_archiving_an_unknown_character_is_refused(self):
        with self.assertRaises(characters.CharacterError):
            characters.archive("nobody")

    def test_the_character_file_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            characters.characters()
        with self.assertRaises(storage.AdultModeStorageError):
            characters.save(self._character())

    def test_the_character_file_is_private(self):
        characters.save(self._character())
        path = characters.characters_path()
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
