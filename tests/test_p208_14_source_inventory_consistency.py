"""P208.14 source inventory consistency regression tests."""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock
import shutil

from core.storage_migration import StorageMigrationError, StorageMigrationService
from core.storage_settings import LibraryStorageSettings, LibraryStorageSettingsStore


class SourceInventoryConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "managed" / "conversations"
        self.archive = self.root / "managed" / "archives"
        self.backups = self.root / "managed" / "backups"
        self.source.mkdir(parents=True)
        self.archive.mkdir(parents=True)
        self.backups.mkdir(parents=True)
        self.destination_parent = self.root / "external"
        self.destination_parent.mkdir()
        self.target = self.destination_parent / "conversations-new"
        self.store = LibraryStorageSettingsStore(self.root / "config" / "storage.json")
        self.settings = LibraryStorageSettings(
            conversation_root=str(self.source),
            conversation_quota_bytes=1024 * 1024,
            archive_root=str(self.archive),
            archive_quota_bytes=1024 * 1024,
            backup_root=str(self.backups),
            backup_quota_bytes=1024 * 1024,
        )
        self.store.save(self.settings)

    def tearDown(self):
        self.temp.cleanup()

    def test_file_added_after_initial_scan_aborts_before_destination_publication(self):
        original = self.source / "existing.json"
        original.write_text('{"initial":true}', encoding="utf-8")
        real_copy = shutil.copy2

        def copy_then_add(src, dst):
            result = real_copy(src, dst)
            (self.source / "late-arrival.json").write_text(
                '{"created_during_migration":true}', encoding="utf-8"
            )
            return result

        service = StorageMigrationService(self.store, safety_margin_bytes=0)
        override = replace(self.settings, conversation_root=str(self.target))
        with mock.patch("core.storage_migration.shutil.copy2", side_effect=copy_then_add):
            with self.assertRaisesRegex(
                StorageMigrationError, "Source directory inventory changed"
            ):
                service.migrate(
                    "conversations", self.target, settings_override=override
                )
        self.assertFalse(self.target.exists())
        self.assertTrue(original.exists())
        self.assertTrue((self.source / "late-arrival.json").exists())
        self.assertEqual(self.store.load().conversation_root, str(self.source))

    def test_file_removed_after_initial_scan_aborts_without_switching_settings(self):
        original = self.source / "removed-during-copy.json"
        original.write_text("preserve source semantics", encoding="utf-8")
        real_copy = shutil.copy2

        def copy_then_remove(src, dst):
            result = real_copy(src, dst)
            Path(src).unlink()
            return result

        service = StorageMigrationService(self.store, safety_margin_bytes=0)
        override = replace(self.settings, conversation_root=str(self.target))
        with mock.patch("core.storage_migration.shutil.copy2", side_effect=copy_then_remove):
            with self.assertRaises(StorageMigrationError):
                service.migrate(
                    "conversations", self.target, settings_override=override
                )
        self.assertFalse(self.target.exists())
        self.assertEqual(self.store.load().conversation_root, str(self.source))

    def test_stable_source_inventory_still_migrates_successfully(self):
        original = self.source / "stable.json"
        original.write_text('{"stable":true}', encoding="utf-8")
        service = StorageMigrationService(self.store, safety_margin_bytes=0)
        override = replace(self.settings, conversation_root=str(self.target))
        result = service.migrate(
            "conversations", self.target, settings_override=override
        )
        self.assertTrue(result.switched)
        self.assertEqual(result.files_copied, 1)
        self.assertEqual(
            (self.target / original.name).read_bytes(), original.read_bytes()
        )
        self.assertTrue(original.exists())


if __name__ == "__main__":
    unittest.main()
