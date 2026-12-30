"""Snapshots: a copy that can be trusted before it is needed, and a rollback that is undoable.

The matrix asks for backup and rollback. A backup is only worth having if it is checked
before the day it is used:

- a snapshot records every file with its checksum;
- secrets are not copied into it, and the files it skipped are named;
- a snapshot that no longer matches its manifest is refused, not restored;
- restoring keeps what is there now in old/, so a rollback can itself be undone;
- a snapshot is restored to the folder it was taken from, not somewhere else.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import state_snapshot as snapshot


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "state"
        (self.root / "config").mkdir(parents=True)
        (self.root / "config" / "settings.json").write_text('{"voice": "ar"}', encoding="utf-8")
        (self.root / "notes.md").write_text("remember this", encoding="utf-8")
        self.folder = Path(self.temp.name) / "snapshots" / "one"

    def make(self, **kwargs):
        return snapshot.create(self.root, self.folder, **kwargs)


class CreateTests(Base):
    def test_a_snapshot_records_every_file_with_its_checksum(self):
        manifest = self.make()
        self.assertEqual(sorted(manifest.files), ["config/settings.json", "notes.md"])
        self.assertEqual(len(manifest.files["notes.md"]), 64)

    def test_the_snapshot_folder_holds_the_files_and_the_manifest(self):
        self.make()
        self.assertTrue((self.folder / "notes.md").is_file())
        self.assertTrue((self.folder / snapshot.MANIFEST_NAME).is_file())

    def test_a_secret_is_not_copied_and_is_named_as_skipped(self):
        (self.root / "secrets.env").write_text("API_KEY=abc", encoding="utf-8")
        (self.root / "app.keystore").write_text("binary", encoding="utf-8")
        manifest = self.make()
        self.assertIn("secrets.env", manifest.skipped)
        self.assertIn("app.keystore", manifest.skipped)
        self.assertFalse((self.folder / "secrets.env").exists())
        self.assertNotIn("secrets.env", manifest.files)

    def test_a_folder_that_is_not_there_is_refused(self):
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.create(Path(self.temp.name) / "nothing", self.folder)

    def test_it_refuses_to_write_over_a_snapshot_that_is_already_there(self):
        self.make()
        with self.assertRaises(snapshot.SnapshotError):
            self.make()


class VerifyTests(Base):
    def test_a_fresh_snapshot_matches_its_manifest(self):
        self.make()
        report = snapshot.verify(self.folder)
        self.assertTrue(report["ok"])
        self.assertEqual(report["files"], 2)

    def test_a_changed_file_is_found(self):
        self.make()
        (self.folder / "notes.md").write_text("something else", encoding="utf-8")
        report = snapshot.verify(self.folder)
        self.assertFalse(report["ok"])
        self.assertEqual(report["changed"], ["notes.md"])

    def test_a_missing_file_is_found(self):
        self.make()
        (self.folder / "notes.md").unlink()
        report = snapshot.verify(self.folder)
        self.assertFalse(report["ok"])
        self.assertEqual(report["missing"], ["notes.md"])

    def test_a_folder_with_no_manifest_is_refused(self):
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.verify(Path(self.temp.name))


class RestoreTests(Base):
    def test_restoring_puts_the_files_back_as_they_were(self):
        self.make()
        (self.root / "notes.md").write_text("changed later", encoding="utf-8")
        report = snapshot.restore(self.folder)
        self.assertEqual(report["restored"], 2)
        self.assertEqual((self.root / "notes.md").read_text(), "remember this")

    def test_what_was_there_is_kept_in_old_not_deleted(self):
        self.make()
        (self.root / "notes.md").write_text("changed later", encoding="utf-8")
        report = snapshot.restore(self.folder)
        self.assertIn("notes.md", report["kept"])
        kept = list((self.folder.parent / snapshot.OLD_DIR_NAME).rglob("notes.md"))
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].read_text(), "changed later")

    def test_a_snapshot_that_does_not_match_its_manifest_is_not_restored(self):
        self.make()
        (self.folder / "notes.md").write_text("tampered", encoding="utf-8")
        with self.assertRaises(snapshot.SnapshotError) as caught:
            snapshot.restore(self.folder)
        self.assertIn("does not match", str(caught.exception))
        self.assertEqual((self.root / "notes.md").read_text(), "remember this")

    def test_a_snapshot_is_restored_to_its_own_folder_and_not_somewhere_else(self):
        self.make()
        elsewhere = Path(self.temp.name) / "elsewhere"
        elsewhere.mkdir()
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.restore(self.folder, elsewhere)

    def test_the_snapshots_in_a_folder_are_listed_newest_first(self):
        self.make(snapshot_id="one")
        second = Path(self.temp.name) / "snapshots" / "two"
        snapshot.create(self.root, second, snapshot_id="two")
        found = snapshot.list_snapshots(Path(self.temp.name) / "snapshots")
        # Newest first: the second snapshot is taken after the first, and its time carries
        # microseconds so two snapshots in the same second still order.
        self.assertEqual([item.id for item in found], ["two", "one"])
        self.assertEqual(snapshot.list_snapshots(Path(self.temp.name) / "nothing"), [])


if __name__ == "__main__":
    unittest.main()
