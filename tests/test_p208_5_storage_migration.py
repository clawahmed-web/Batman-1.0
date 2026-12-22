"""P208.5 verified storage migration tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.storage_settings import LibraryStorageSettings, LibraryStorageSettingsStore
from core.storage_migration import StorageMigrationError, StorageMigrationService


class StorageMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / "source"
        self.source.mkdir()
        self.parent = self.base / "new-volume"
        self.parent.mkdir()
        self.store = LibraryStorageSettingsStore(self.base / "config" / "storage.json")
        self.settings = LibraryStorageSettings(
            conversation_root=str(self.source),
            conversation_quota_bytes=1024 * 1024,
        )
        self.store.save(self.settings)

    def test_verified_migration_switches_settings_and_retains_old_source(self):
        nested = self.source / "Jarvis"
        nested.mkdir()
        (nested / "transcript.json").write_bytes(b"conversation data" * 100)
        target = self.parent / "Conversations"
        result = StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
            "conversations", target
        )
        self.assertTrue(result.switched)
        self.assertTrue(result.source_retained)
        self.assertEqual(result.files_copied, 1)
        self.assertEqual(
            (target / "Jarvis" / "transcript.json").read_bytes(),
            (self.source / "Jarvis" / "transcript.json").read_bytes(),
        )
        self.assertTrue(self.source.exists())
        self.assertEqual(Path(self.store.load().conversation_root), target)


    def test_relative_or_traversing_destination_is_rejected_before_copy(self):
        (self.source / "one.txt").write_text("source", encoding="utf-8")
        service = StorageMigrationService(self.store, safety_margin_bytes=0)
        with self.assertRaises(ValueError):
            service.migrate("conversations", "relative-target")
        with self.assertRaises(ValueError):
            service.migrate("conversations", self.parent / ".." / "outside")
        self.assertTrue((self.source / "one.txt").exists())
        self.assertEqual(self.store.load(), self.settings)


    def test_destination_category_quota_is_checked_before_copy(self):
        (self.source / "data.bin").write_bytes(b"x" * 200)
        too_small = LibraryStorageSettings(
            conversation_root=str(self.source),
            conversation_quota_bytes=100,
        )
        self.store.save(too_small)
        target = self.parent / "too-small-quota"
        with self.assertRaisesRegex(StorageMigrationError, "quota is too small"):
            StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                "conversations", target
            )
        self.assertTrue((self.source / "data.bin").exists())
        self.assertFalse(target.exists())
        self.assertEqual(self.store.load(), too_small)


    def test_migration_commits_location_and_new_quota_together(self):
        (self.source / "one.txt").write_text("source", encoding="utf-8")
        target = self.parent / "new-conversations"
        override = LibraryStorageSettings(
            conversation_root=str(target),
            conversation_quota_bytes=2048,
            warning_ratio=0.9,
        )
        StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
            "conversations", target, settings_override=override
        )
        self.assertEqual(self.store.load(), override)

    def test_migration_rejects_invalid_settings_override_before_copy(self):
        (self.source / "one.txt").write_text("source", encoding="utf-8")
        target = self.parent / "new-conversations"
        override = LibraryStorageSettings(
            conversation_root=str(target),
            conversation_quota_bytes=2048,
            archive_root=str(self.base / "different-archive"),
            archive_quota_bytes=1000,
        )
        with self.assertRaisesRegex(StorageMigrationError, "one storage location"):
            StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                "conversations", target, settings_override=override
            )
        self.assertFalse(target.exists())
        self.assertEqual(self.store.load(), self.settings)

    def test_existing_destination_is_never_overwritten(self):
        (self.source / "one.txt").write_text("source", encoding="utf-8")
        target = self.parent / "already-there"
        target.mkdir()
        (target / "keep.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(StorageMigrationError):
            StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                "conversations", target
            )
        self.assertEqual((target / "keep.txt").read_text(encoding="utf-8"), "keep")
        self.assertEqual(self.store.load(), self.settings)

    def test_insufficient_destination_space_leaves_source_and_settings_unchanged(self):
        (self.source / "large.bin").write_bytes(b"x" * 4096)
        fake_usage = type("Usage", (), {"free": 100, "total": 1000, "used": 900})()
        with patch("core.storage_migration.shutil.disk_usage", return_value=fake_usage):
            with self.assertRaisesRegex(StorageMigrationError, "Insufficient"):
                StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                    "conversations", self.parent / "target"
                )
        self.assertTrue((self.source / "large.bin").exists())
        self.assertEqual(self.store.load(), self.settings)
        self.assertFalse((self.parent / "target").exists())

    def test_source_symlink_is_rejected_without_following_it(self):
        external = self.base / "external"
        external.mkdir()
        (external / "secret.txt").write_text("secret", encoding="utf-8")
        link = self.base / "linked-source"
        try:
            link.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        linked_settings = LibraryStorageSettings(
            conversation_root=str(link), conversation_quota_bytes=1000
        )
        self.store.save(linked_settings)
        with self.assertRaises(StorageMigrationError):
            StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                "conversations", self.parent / "target"
            )
        self.assertTrue((external / "secret.txt").exists())

    def test_copy_failure_cleans_staging_and_keeps_source_active(self):
        (self.source / "one.txt").write_text("source", encoding="utf-8")
        with patch("core.storage_migration.shutil.copy2", side_effect=OSError("copy failed")):
            with self.assertRaises(StorageMigrationError):
                StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                    "conversations", self.parent / "target"
                )
        self.assertTrue((self.source / "one.txt").exists())
        self.assertEqual(self.store.load(), self.settings)
        self.assertFalse((self.parent / "target").exists())
        self.assertEqual(list(self.parent.glob(".batman-storage-migration-*")), [])

    def test_settings_switch_failure_keeps_verified_copy_and_old_source(self):
        (self.source / "one.txt").write_text("source", encoding="utf-8")

        class FailingSettingsStore:
            def load(inner_self):
                return self.settings
            def save(inner_self, value):
                raise OSError("settings disk unavailable")

        target = self.parent / "verified-copy"
        with self.assertRaisesRegex(StorageMigrationError, "settings were not switched"):
            StorageMigrationService(
                FailingSettingsStore(), safety_margin_bytes=0
            ).migrate("conversations", target)
        self.assertTrue((target / "one.txt").exists())
        self.assertTrue((self.source / "one.txt").exists())
        self.assertEqual(self.store.load(), self.settings)

    def test_empty_source_can_be_migrated_without_data_loss(self):
        target = self.parent / "empty-conversations"
        result = StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
            "conversations", target
        )
        self.assertEqual(result.files_copied, 0)
        self.assertTrue(target.is_dir())
        self.assertTrue(self.source.is_dir())
        self.assertEqual(Path(self.store.load().conversation_root), target)


    def test_unreadable_source_tree_fails_closed(self):
        (self.source / "file.txt").write_text("content", encoding="utf-8")

        def fail_walk(*args, **kwargs):
            kwargs["onerror"](PermissionError("simulated unreadable directory"))
            return iter(())

        with patch("core.storage_migration.os.walk", side_effect=fail_walk):
            with self.assertRaisesRegex(StorageMigrationError, "complete source"):
                StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                    "conversations", self.parent / "target"
                )
        self.assertTrue((self.source / "file.txt").exists())
        self.assertEqual(self.store.load(), self.settings)
        self.assertFalse((self.parent / "target").exists())

    def test_unconfigured_archive_cannot_be_migrated(self):
        with self.assertRaises(StorageMigrationError):
            StorageMigrationService(self.store, safety_margin_bytes=0).migrate(
                "archive", self.parent / "archive"
            )


if __name__ == "__main__":
    unittest.main()
