"""P208.104: mode sessions stay in their own folder and open only when unlocked."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_sessions as sessions, adult_mode_storage as storage


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.normal = self.root / "conversations"
        self.normal.mkdir()

    def test_a_normal_folder_cannot_be_the_mode_root(self):
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.assert_separate(storage.root())

    def test_a_normal_folder_inside_the_mode_root_is_refused(self):
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.assert_separate(storage.sessions_root() / "conversations")

    def test_a_normal_folder_that_contains_the_mode_root_is_refused(self):
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.assert_separate(self.root)

    def test_two_separate_folders_are_allowed(self):
        self.assertEqual(sessions.assert_separate(self.normal), self.normal.resolve())

    def test_a_normal_store_is_built_only_for_a_separate_folder(self):
        store = sessions.normal_store(self.normal)
        self.assertFalse(storage.is_explicit_path(store._directory))
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.normal_store(storage.root())

    def test_the_mode_store_opens_only_while_the_mode_is_unlocked(self):
        with self.assertRaises(storage.AdultModeStorageError):
            sessions.mode_store()
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.assertTrue(storage.is_explicit_path(sessions.mode_store()._directory))
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            sessions.mode_store()

    def test_the_mode_store_lives_under_the_mode_root(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        store = sessions.mode_store()
        self.assertEqual(Path(store._directory), storage.sessions_root())
        self.assertTrue(storage.sessions_root().is_dir())

    def test_the_two_stores_never_point_at_the_same_folder(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        mode = sessions.mode_store()
        normal = sessions.normal_store(self.normal)
        self.assertNotEqual(Path(mode._directory).resolve(), Path(normal._directory).resolve())
        self.assertFalse(storage.is_explicit_path(normal._directory))

    def test_mode_profile_names_live_in_their_own_namespace(self):
        self.assertEqual(sessions.profile_id("Jarvis"), "explicit-jarvis")
        self.assertEqual(sessions.profile_id("Story Mode"), "explicit-story-mode")
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.profile_id("!!")
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.profile_id("   ")
        with self.assertRaises(sessions.AdultModeSessionError):
            sessions.profile_id("x" * 60)

    def test_the_window_builds_the_normal_store_through_the_guard(self):
        source = Path(__file__).resolve().parents[1] / "app" / "gui" / "window.py"
        if not source.is_file():  # pragma: no cover - layout without the GUI
            self.skipTest("window.py is not present")
        text = source.read_text(encoding="utf-8")
        self.assertIn("adult_mode_sessions.assert_separate", text)
        self.assertIn("adult_mode_sessions.assert_separate(storage_settings.conversation_root)", text)


if __name__ == "__main__":
    unittest.main()
