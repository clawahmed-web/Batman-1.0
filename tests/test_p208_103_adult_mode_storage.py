"""P208.103: the Adult Fantasy Mode storage boundary."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_storage as storage


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_mode_root_is_its_own_directory(self):
        self.assertEqual(storage.root(), self.root / "explicit")
        self.assertEqual(storage.sessions_root(), self.root / "explicit" / "sessions")
        self.assertFalse(storage.is_explicit_path(self.root / "conversations"))

    def test_directories_are_created_private(self):
        storage.prepare_directories()
        for directory in (storage.root(), storage.sessions_root(), storage.archives_root()):
            self.assertTrue(directory.is_dir())
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700, directory.name)

    def test_paths_inside_the_root_are_accepted_and_outside_refused(self):
        inside = storage.sessions_root() / "session.json"
        self.assertTrue(storage.is_explicit_path(inside))
        self.assertEqual(storage.require_inside_root(inside), inside)
        with self.assertRaises(storage.AdultModeStorageError):
            storage.require_inside_root(self.root / "conversations" / "session.json")

    def test_a_traversal_path_is_not_inside_the_root(self):
        sneaky = storage.sessions_root() / ".." / ".." / "conversations" / "x.json"
        self.assertFalse(storage.is_explicit_path(sneaky))

    def test_normal_listings_drop_mode_rows(self):
        rows = [
            {"path": str(self.root / "conversations" / "a.json")},
            {"path": str(storage.sessions_root() / "b.json")},
            {"path": str(self.root / "conversations" / "c.json")},
        ]
        visible = storage.filter_visible(rows, key=lambda row: row["path"])
        self.assertEqual([row["path"].rsplit(os.sep, 1)[-1] for row in visible], ["a.json", "c.json"])

    def test_reading_mode_data_needs_an_unlocked_mode(self):
        with self.assertRaisesRegex(storage.AdultModeStorageError, "not activated"):
            storage.require_unlocked("export")
        adult_mode.activate("correct horse battery", confirm_adult=True)
        storage.require_unlocked("export")
        adult_mode.lock()
        with self.assertRaisesRegex(storage.AdultModeStorageError, "locked"):
            storage.require_unlocked("export")

    def test_mode_data_belongs_to_one_profile(self):
        storage.assert_owner("explicit", "explicit")
        with self.assertRaises(storage.AdultModeStorageError):
            storage.assert_owner("alfred", "explicit")
        with self.assertRaises(storage.AdultModeStorageError):
            storage.assert_owner(None, "explicit")

    def test_a_row_that_cannot_be_inspected_is_not_shown(self):
        def broken(_row):
            raise ValueError("no path")

        rows = [{"title": "private"}]
        self.assertEqual(storage.filter_visible(rows, key=broken), [])

    def test_rows_without_a_path_stay_visible(self):
        rows = [{"title": "ordinary"}, {"title": "no path"}]
        self.assertEqual(storage.filter_visible(rows, key=lambda row: row.get("path")), rows)


if __name__ == "__main__":
    unittest.main()
