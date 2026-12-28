"""P208.105: mode appearance lives in its own folder and is invisible to Normal Mode."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_appearance as appearance, adult_mode_storage as storage


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeAppearanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.normal = self.root / "appearance"
        self.normal.mkdir()

    def test_the_mode_appearance_lives_under_the_mode_root(self):
        self.assertEqual(appearance.root(), storage.root() / "appearance")
        self.assertTrue(storage.is_explicit_path(appearance.root()))

    def test_a_normal_folder_cannot_be_the_mode_root(self):
        with self.assertRaises(appearance.AdultModeAppearanceError):
            appearance.assert_separate(storage.root())

    def test_a_normal_folder_inside_the_mode_appearance_is_refused(self):
        with self.assertRaises(appearance.AdultModeAppearanceError):
            appearance.assert_separate(appearance.root() / "avatars")

    def test_a_normal_folder_that_contains_the_mode_root_is_refused(self):
        with self.assertRaises(appearance.AdultModeAppearanceError):
            appearance.assert_separate(self.root)

    def test_two_separate_folders_are_allowed(self):
        self.assertEqual(appearance.assert_separate(self.normal), self.normal.resolve())

    def test_the_mode_store_opens_only_while_the_mode_is_unlocked(self):
        profiles = ("explicit-jarvis",)
        with self.assertRaises(storage.AdultModeStorageError):
            appearance.mode_store(profiles)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        store = appearance.mode_store(profiles)
        self.assertTrue(Path(store.profile_dir("explicit-jarvis")).is_relative_to(appearance.root()))
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            appearance.mode_store(profiles)

    def test_the_mode_appearance_folder_is_private(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        appearance.mode_store(("explicit-jarvis",))
        self.assertTrue(appearance.root().is_dir())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(appearance.root().stat().st_mode), 0o700)

    def test_a_normal_profile_cannot_own_mode_appearance(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        with self.assertRaises(appearance.AdultModeAppearanceError):
            appearance.mode_store(("jarvis",))
        with self.assertRaises(appearance.AdultModeAppearanceError):
            appearance.mode_store(())

    def test_a_normal_appearance_store_cannot_write_inside_the_mode_root(self):
        with self.assertRaises(appearance.AdultModeAppearanceError):
            from core.avatar_profiles import AvatarProfileStore

            AvatarProfileStore(storage.root(), allowed_profiles=("jarvis",))

    def test_a_normal_appearance_store_elsewhere_is_allowed(self):
        from core.avatar_profiles import AvatarProfileStore

        store = AvatarProfileStore(self.normal, allowed_profiles=("jarvis",))
        self.assertFalse(storage.is_explicit_path(store.path_for("jarvis")))

    def test_the_mode_owns_its_own_appearance_registry(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        store = appearance.profile_store(("explicit-jarvis",))
        self.assertTrue(storage.is_explicit_path(store.path_for("explicit-jarvis")))
        with self.assertRaises(ValueError):
            store.path_for("jarvis")

    def test_the_mode_registry_needs_the_mode_unlocked(self):
        with self.assertRaises(storage.AdultModeStorageError):
            appearance.profile_store(("explicit-jarvis",))

    def test_normal_lists_drop_mode_rows(self):
        rows = [{"path": self.normal / "jarvis.vrm"}, {"path": appearance.root() / "jarvis.vrm"}]
        visible = appearance.visible(rows, key=lambda row: row["path"])
        self.assertEqual(visible, rows[:1])

    def test_a_row_without_a_path_stays_visible(self):
        rows = [{"name": "Jarvis"}, {"path": None}]
        self.assertEqual(appearance.visible(rows, key=lambda row: row.get("path")), rows)


if __name__ == "__main__":
    unittest.main()
