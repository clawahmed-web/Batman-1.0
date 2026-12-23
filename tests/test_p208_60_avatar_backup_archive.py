"""P208.60 independent retained VRM archive inventory/export tests."""
import hashlib
import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from core.avatar_backup_archive import (
    export_retained_avatar_backup,
    list_retained_avatar_backups,
    restore_retained_avatar_backup,
)
from core.avatar_model_restore import import_vrm_model, restore_avatar_model_backup
from core.avatar_model_store import AvatarModelStore


def valid_vrm(marker=0):
    document = {
        "asset": {"version": "2.0"},
        "nodes": [{"extras": {"marker": marker}}],
        "meshes": [{}],
        "skins": [{}],
        "extensionsUsed": ["VRMC_vrm"],
        "extensions": {"VRMC_vrm": {}},
    }
    chunk = json.dumps(document, separators=(",", ":")).encode("utf-8")
    chunk += b" " * ((4 - len(chunk) % 4) % 4)
    total = 12 + 8 + len(chunk)
    return (
        b"glTF"
        + struct.pack("<II", 2, total)
        + struct.pack("<II", len(chunk), 0x4E4F534A)
        + chunk
    )


class RetainedAvatarArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = AvatarModelStore(
            self.root / "models", allowed_profiles={"jarvis", "edith"}
        )
        self.source = self.root / "incoming.vrm"
        self.source.write_bytes(valid_vrm(2))
        self.store.save("jarvis", valid_vrm(1))
        result = import_vrm_model(
            self.source, "jarvis", avatar_store=self.store, replace_existing=True
        )
        self.backup_id = result["backup_id"]

    def test_inventory_includes_removed_assistant_backup_without_reassignment(self):
        items = list_retained_avatar_backups(
            avatar_store=self.store, active_profile_ids={"edith"}
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["profile_id"], "jarvis")
        self.assertFalse(items[0]["profile_active"])
        self.assertEqual(items[0]["backup_id"], self.backup_id)
        self.assertEqual(items[0]["sha256"], hashlib.sha256(valid_vrm(1)).hexdigest())

    def test_inventory_marks_backup_for_active_original_assistant(self):
        items = list_retained_avatar_backups(
            avatar_store=self.store, active_profile_ids={"jarvis", "edith"}
        )
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["profile_active"])

    def test_empty_inventory_does_not_create_storage(self):
        empty_store = AvatarModelStore(
            self.root / "empty-models", allowed_profiles={"jarvis"}
        )
        self.assertEqual(
            list_retained_avatar_backups(
                avatar_store=empty_store, active_profile_ids=set()
            ),
            [],
        )
        self.assertFalse(empty_store.root.exists())

    def test_export_package_preserves_original_owner_and_integrity(self):
        destination = self.root / "exports" / "jarvis-older-avatar.zip"
        destination.parent.mkdir()
        result = export_retained_avatar_backup(
            "jarvis", self.backup_id, destination, avatar_store=self.store
        )
        self.assertEqual(result["profile_id"], "jarvis")
        self.assertTrue(destination.is_file())
        with zipfile.ZipFile(destination) as package:
            self.assertEqual(
                set(package.namelist()),
                {"manifest.json", "metadata.json", "avatar.vrm"},
            )
            manifest = json.loads(package.read("manifest.json"))
            self.assertEqual(manifest["original_profile_id"], "jarvis")
            self.assertEqual(manifest["backup_id"], self.backup_id)
            self.assertEqual(
                hashlib.sha256(package.read("avatar.vrm")).hexdigest(),
                manifest["sha256"],
            )
            metadata = json.loads(package.read("metadata.json"))
            self.assertEqual(metadata["profile_id"], "jarvis")
            self.assertEqual(package.read("avatar.vrm"), valid_vrm(1))

    def test_export_never_overwrites_existing_destination(self):
        destination = self.root / "existing.zip"
        destination.write_bytes(b"owner-data")
        with self.assertRaises(FileExistsError):
            export_retained_avatar_backup(
                "jarvis", self.backup_id, destination, avatar_store=self.store
            )
        self.assertEqual(destination.read_bytes(), b"owner-data")

    def test_export_rejects_symlinked_destination_parent(self):
        real_dir = self.root / "real-export-dir"
        real_dir.mkdir()
        link = self.root / "linked-export-dir"
        try:
            link.symlink_to(real_dir, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")
        with self.assertRaises(ValueError):
            export_retained_avatar_backup(
                "jarvis", self.backup_id, link / "backup.zip",
                avatar_store=self.store,
            )
        self.assertEqual(list(real_dir.iterdir()), [])

    def test_cross_assistant_restore_is_rejected(self):
        with self.assertRaises(ValueError):
            restore_avatar_model_backup(
                "edith", self.backup_id, avatar_store=self.store
            )
        self.assertFalse(self.store.has_model("edith"))

    def test_restore_requires_original_assistant_identity_to_be_active(self):
        with self.assertRaises(ValueError):
            restore_retained_avatar_backup(
                "jarvis", self.backup_id, avatar_store=self.store,
                active_profile_ids={"edith"},
            )
        restored = restore_retained_avatar_backup(
            "jarvis", self.backup_id, avatar_store=self.store,
            active_profile_ids={"jarvis", "edith"},
        )
        self.assertEqual(restored["restored_backup_id"], self.backup_id)
        self.assertEqual(self.store.load("jarvis"), valid_vrm(1))
        self.assertFalse(self.store.has_model("edith"))

    def test_archive_inventory_rejects_symlinked_backup_owner(self):
        backup_root = self.store.root / ".backups"
        outside = self.root / "outside-owner"
        outside.mkdir()
        link = backup_root / "ghost"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")
        with self.assertRaises(ValueError):
            list_retained_avatar_backups(
                avatar_store=self.store, active_profile_ids={"jarvis"}
            )


if __name__ == "__main__":
    unittest.main()
