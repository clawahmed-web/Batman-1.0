"""P208.57 Avatar Studio no longer uses destructive avatar save/delete paths."""
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core.avatar_model_restore import (
    AvatarModelRestoreError,
    archive_avatar_model,
    list_avatar_model_backups,
    restore_avatar_model_backup,
)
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
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(chunk), 0x4E4F534A) + chunk


class AvatarModelLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = AvatarModelStore(self.root / "models", allowed_profiles={"jarvis", "edith"})

    def test_archive_removes_active_model_but_retains_restorable_backup(self):
        model = valid_vrm(7)
        self.store.save("jarvis", model)
        self.store.set_hud_enabled("jarvis", True)
        result = archive_avatar_model("jarvis", avatar_store=self.store)
        self.assertFalse(self.store.has_model("jarvis"))
        self.assertFalse(self.store.hud_enabled("jarvis"))
        self.assertEqual(len(list_avatar_model_backups("jarvis", avatar_store=self.store)), 1)
        backup = self.store.root / ".backups" / "jarvis" / result["backup_id"]
        self.assertEqual((backup / "avatar.vrm").read_bytes(), model)
        restored = restore_avatar_model_backup(
            "jarvis", result["backup_id"], avatar_store=self.store
        )
        self.assertEqual(self.store.load("jarvis"), model)
        self.assertEqual(restored["restored_backup_id"], result["backup_id"])
        self.assertEqual(len(list_avatar_model_backups("jarvis", avatar_store=self.store)), 1)

    def test_archive_is_profile_scoped(self):
        jarvis = valid_vrm(1)
        edith = valid_vrm(2)
        self.store.save("jarvis", jarvis)
        self.store.save("edith", edith)
        archive_avatar_model("jarvis", avatar_store=self.store)
        self.assertFalse(self.store.has_model("jarvis"))
        self.assertEqual(self.store.load("edith"), edith)
        self.assertEqual(list_avatar_model_backups("edith", avatar_store=self.store), [])

    def test_archive_refuses_invalid_existing_model_without_moving_it(self):
        directory = self.store.profile_dir("jarvis")
        directory.mkdir(parents=True)
        (directory / "avatar.vrm").write_bytes(b"invalid")
        (directory / "metadata.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(AvatarModelRestoreError):
            archive_avatar_model("jarvis", avatar_store=self.store)
        self.assertTrue(directory.exists())
        self.assertEqual(list_avatar_model_backups("jarvis", avatar_store=self.store), [])

    def test_hud_update_failure_rolls_back_archive(self):
        model = valid_vrm(3)
        self.store.save("jarvis", model)
        with mock.patch.object(self.store, "set_hud_enabled", side_effect=OSError("write failed")):
            with self.assertRaises(OSError):
                archive_avatar_model("jarvis", avatar_store=self.store)
        self.assertEqual(self.store.load("jarvis"), model)
        self.assertEqual(list_avatar_model_backups("jarvis", avatar_store=self.store), [])

    def test_avatar_studio_routes_import_and_remove_through_safe_service(self):
        source = (Path(__file__).resolve().parents[1] / "app" / "gui" /
                  "avatar_creator.py").read_text(encoding="utf-8")
        self.assertIn("import_vrm_model(", source)
        self.assertIn("archive_avatar_model(", source)
        self.assertIn("RESTORE BACKUP", source)
        self.assertIn("list_avatar_model_backups(", source)
        self.assertIn("restore_avatar_model_backup(", source)
        self.assertIn("QInputDialog.getItem(", source)
        self.assertIn("Confirm VRM replacement", source)
        self.assertIn("Remove the active full-body model", source)
        self.assertIn("QMessageBox.StandardButton.No", source)
        self.assertNotIn("self.models.save(", source)
        self.assertNotIn("self.models.delete(", source)


if __name__ == "__main__":
    unittest.main()
