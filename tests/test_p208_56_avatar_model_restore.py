"""P208.56 transactional VRM import, backup and restore regressions."""
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core.avatar_model_restore import (
    AvatarModelRestoreError,
    import_vrm_model,
    list_avatar_model_backups,
    restore_avatar_model_backup,
)
from core.avatar_model_store import AvatarModelStore


def valid_vrm(marker: int = 0) -> bytes:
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
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(chunk), 0x4E4F534A) + chunk


class AvatarModelRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = AvatarModelStore(self.root / "models", allowed_profiles={"jarvis", "edith"})
        self.source = self.root / "incoming.vrm"
        self.source.write_bytes(valid_vrm(2))

    def test_import_new_model_without_touching_source(self):
        original = self.source.read_bytes()
        result = import_vrm_model(self.source, "jarvis", avatar_store=self.store)
        self.assertIsNone(result["backup_id"])
        self.assertFalse(result["replaced_existing"])
        self.assertEqual(self.store.load("jarvis"), original)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.store.metadata("jarvis")["sha256"], result["sha256"])

    def test_listing_backups_without_any_history_does_not_create_storage(self):
        self.assertEqual(list_avatar_model_backups("jarvis", avatar_store=self.store), [])
        self.assertFalse(self.store.root.exists())

    def test_existing_model_requires_explicit_replace(self):
        old = valid_vrm(1)
        self.store.save("jarvis", old)
        with self.assertRaises(AvatarModelRestoreError):
            import_vrm_model(self.source, "jarvis", avatar_store=self.store)
        self.assertEqual(self.store.load("jarvis"), old)
        self.assertEqual(list_avatar_model_backups("jarvis", avatar_store=self.store), [])

    def test_replace_retains_verified_backup(self):
        old = valid_vrm(1)
        self.store.save("jarvis", old)
        result = import_vrm_model(
            self.source, "jarvis", avatar_store=self.store, replace_existing=True
        )
        self.assertTrue(result["replaced_existing"])
        self.assertEqual(self.store.load("jarvis"), self.source.read_bytes())
        backups = list_avatar_model_backups("jarvis", avatar_store=self.store)
        self.assertEqual([item["backup_id"] for item in backups], [result["backup_id"]])
        backup = self.store.root / ".backups" / "jarvis" / result["backup_id"]
        self.assertEqual((backup / "avatar.vrm").read_bytes(), old)

    def test_invalid_vrm_does_not_mutate_current_model(self):
        old = valid_vrm(1)
        self.store.save("jarvis", old)
        self.source.write_bytes(b"not a vrm")
        with self.assertRaises(AvatarModelRestoreError):
            import_vrm_model(
                self.source, "jarvis", avatar_store=self.store, replace_existing=True
            )
        self.assertEqual(self.store.load("jarvis"), old)
        self.assertEqual(list_avatar_model_backups("jarvis", avatar_store=self.store), [])

    def test_symlink_source_is_rejected(self):
        outside = self.root / "outside.vrm"
        outside.write_bytes(valid_vrm())
        link = self.root / "linked.vrm"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unavailable")
        with self.assertRaises(AvatarModelRestoreError):
            import_vrm_model(link, "jarvis", avatar_store=self.store)
        self.assertFalse(self.store.has_model("jarvis"))
        self.assertTrue(outside.exists())

    def test_managed_storage_source_is_rejected(self):
        self.store.save("jarvis", valid_vrm(1))
        source = self.store.path_for("jarvis")
        with self.assertRaises(AvatarModelRestoreError):
            import_vrm_model(source, "edith", avatar_store=self.store)
        self.assertFalse(self.store.has_model("edith"))

    def test_backup_restore_keeps_current_model_as_another_backup(self):
        first = valid_vrm(1)
        second = valid_vrm(2)
        self.store.save("jarvis", first)
        imported = import_vrm_model(
            self.source, "jarvis", avatar_store=self.store, replace_existing=True
        )
        self.assertEqual(self.store.load("jarvis"), second)
        restored = restore_avatar_model_backup(
            "jarvis", imported["backup_id"], avatar_store=self.store
        )
        self.assertEqual(self.store.load("jarvis"), first)
        self.assertNotEqual(restored["current_model_backup_id"], imported["backup_id"])
        backups = list_avatar_model_backups("jarvis", avatar_store=self.store)
        self.assertEqual({item["backup_id"] for item in backups},
                         {imported["backup_id"], restored["current_model_backup_id"]})

    def test_backup_isolation_prevents_cross_profile_restore(self):
        self.store.save("jarvis", valid_vrm(1))
        result = import_vrm_model(
            self.source, "jarvis", avatar_store=self.store, replace_existing=True
        )
        with self.assertRaises(AvatarModelRestoreError):
            restore_avatar_model_backup("edith", result["backup_id"], avatar_store=self.store)
        self.assertFalse(self.store.has_model("edith"))

    def test_tampered_backup_fails_closed(self):
        self.store.save("jarvis", valid_vrm(1))
        result = import_vrm_model(
            self.source, "jarvis", avatar_store=self.store, replace_existing=True
        )
        backup = self.store.root / ".backups" / "jarvis" / result["backup_id"]
        (backup / "metadata.json").write_text(
            json.dumps({"profile_id": "jarvis", "file_name": "avatar.vrm",
                        "size_bytes": 1, "sha256": "0" * 64}),
            encoding="utf-8",
        )
        with self.assertRaises(AvatarModelRestoreError):
            list_avatar_model_backups("jarvis", avatar_store=self.store)
        self.assertEqual(self.store.load("jarvis"), self.source.read_bytes())

    def test_symlinked_backup_entry_fails_closed(self):
        self.store.save("jarvis", valid_vrm(1))
        import_vrm_model(
            self.source, "jarvis", avatar_store=self.store, replace_existing=True
        )
        parent = self.store.root / ".backups" / "jarvis"
        outside = self.root / "outside-backup"
        outside.mkdir()
        (outside / "avatar.vrm").write_bytes(valid_vrm(3))
        (outside / "metadata.json").write_text("{}", encoding="utf-8")
        try:
            (parent / "linked").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unavailable")
        with self.assertRaises(AvatarModelRestoreError):
            list_avatar_model_backups("jarvis", avatar_store=self.store)

    def test_failed_publication_rolls_back_without_leaving_stale_backup(self):
        old = valid_vrm(1)
        self.store.save("jarvis", old)
        real_replace = __import__("os").replace
        calls = []

        def fail_second_stage(source, target):
            calls.append((Path(source), Path(target)))
            if len(calls) == 2:
                raise OSError("simulated publication failure")
            return real_replace(source, target)

        with mock.patch("core.avatar_model_restore.os.replace", side_effect=fail_second_stage):
            with self.assertRaises(OSError):
                import_vrm_model(
                    self.source, "jarvis", avatar_store=self.store, replace_existing=True
                )
        self.assertEqual(self.store.load("jarvis"), old)
        self.assertEqual(list_avatar_model_backups("jarvis", avatar_store=self.store), [])

    def test_unknown_profile_and_invalid_backup_identifier_are_rejected(self):
        with self.assertRaises(ValueError):
            import_vrm_model(self.source, "../outside", avatar_store=self.store)
        with self.assertRaises(AvatarModelRestoreError):
            restore_avatar_model_backup("../outside", "anything", avatar_store=self.store)
        with self.assertRaises(AvatarModelRestoreError):
            restore_avatar_model_backup("jarvis", "../escape", avatar_store=self.store)


if __name__ == "__main__":
    unittest.main()
