"""P208.63 retained VRM archive corruption and rollback regressions."""
import hashlib
import json
import unittest
from unittest.mock import patch

from core.avatar_backup_archive import (
    export_retained_avatar_backup,
    list_retained_avatar_backups,
    restore_retained_avatar_backup,
)


class RetainedAvatarArchiveIntegrityTests(unittest.TestCase):
    def test_corrupt_backup_model_blocks_inventory_export_and_restore_without_touching_current(self):
        current_before = self.store.load("jarvis")
        backup_dir = self.store.root / ".backups" / "jarvis" / self.backup_id
        model_path = backup_dir / "avatar.vrm"
        damaged = bytearray(model_path.read_bytes())
        damaged[-1] ^= 0x01
        model_path.write_bytes(damaged)

        with self.assertRaises(ValueError):
            list_retained_avatar_backups(
                avatar_store=self.store, active_profile_ids={"jarvis"}
            )

        destination = self.root / "corrupt-export.zip"
        with self.assertRaises(ValueError):
            export_retained_avatar_backup(
                "jarvis", self.backup_id, destination, avatar_store=self.store
            )
        self.assertFalse(destination.exists())

        with self.assertRaises(ValueError):
            restore_retained_avatar_backup(
                "jarvis", self.backup_id, avatar_store=self.store,
                active_profile_ids={"jarvis"},
            )

        self.assertEqual(self.store.load("jarvis"), current_before)
        self.assertTrue(backup_dir.is_dir())

    def test_metadata_digest_tampering_blocks_archive_inventory(self):
        backup_dir = self.store.root / ".backups" / "jarvis" / self.backup_id
        metadata_path = backup_dir / "metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["sha256"] = "0" * 64
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "integrity"):
            list_retained_avatar_backups(
                avatar_store=self.store, active_profile_ids={"jarvis"}
            )

    def test_successful_restore_retains_both_original_backup_and_replaced_current_model(self):
        restored = restore_retained_avatar_backup(
            "jarvis", self.backup_id, avatar_store=self.store,
            active_profile_ids={"jarvis"},
        )
        self.assertEqual(restored["restored_backup_id"], self.backup_id)
        self.assertEqual(self.store.load("jarvis"), self.original_model)

        inventory = list_retained_avatar_backups(
            avatar_store=self.store, active_profile_ids={"jarvis"}
        )
        by_id = {item["backup_id"]: item for item in inventory}
        self.assertIn(self.backup_id, by_id)
        self.assertIsNotNone(restored["current_model_backup_id"])
        self.assertIn(restored["current_model_backup_id"], by_id)
        self.assertEqual(
            by_id[self.backup_id]["sha256"],
            hashlib.sha256(self.original_model).hexdigest(),
        )
        self.assertEqual(
            by_id[restored["current_model_backup_id"]]["sha256"],
            hashlib.sha256(self.replaced_model).hexdigest(),
        )

    def test_failed_atomic_export_publication_cleans_temporary_file(self):
        destination = self.root / "exports" / "never-published.zip"
        destination.parent.mkdir()
        with patch("core.avatar_backup_archive.os.link", side_effect=OSError("simulated publication failure")):
            with self.assertRaisesRegex(OSError, "publication failure"):
                export_retained_avatar_backup(
                    "jarvis", self.backup_id, destination, avatar_store=self.store
                )

        self.assertFalse(destination.exists())
        self.assertEqual(list(destination.parent.iterdir()), [])


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from test_p208_60_avatar_backup_archive import RetainedAvatarArchiveTests

    class P20863Fixture(RetainedAvatarArchiveTests):
        def setUp(self):
            super().setUp()
            self.original_model = __import__(
                "test_p208_60_avatar_backup_archive"
            ).valid_vrm(1)
            self.replaced_model = __import__(
                "test_p208_60_avatar_backup_archive"
            ).valid_vrm(2)

    class P20863ExecutableTests(
        P20863Fixture, RetainedAvatarArchiveIntegrityTests
    ):
        pass

    unittest.main()
