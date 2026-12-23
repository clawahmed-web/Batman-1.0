"""P208.58 regressions for non-destructive legacy AvatarModelStore APIs."""
import json
import struct
import tempfile
import unittest
from pathlib import Path

from core.avatar_model_restore import (
    AvatarModelRestoreError,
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
    return (
        b"glTF"
        + struct.pack("<II", 2, total)
        + struct.pack("<II", len(chunk), 0x4E4F534A)
        + chunk
    )


class LegacyAvatarApiSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "models"
        self.store = AvatarModelStore(
            self.root, allowed_profiles={"jarvis", "edith"}
        )

    def test_legacy_save_retains_every_replaced_model(self):
        first, second, third = valid_vrm(1), valid_vrm(2), valid_vrm(3)
        self.store.save("jarvis", first)
        self.store.save("jarvis", second)
        self.store.save("jarvis", third)

        backups = list_avatar_model_backups("jarvis", avatar_store=self.store)
        self.assertEqual(len(backups), 2)
        self.assertEqual(self.store.load("jarvis"), third)

        retained = set()
        for backup in backups:
            restore_avatar_model_backup(
                "jarvis", backup["backup_id"], avatar_store=self.store
            )
            retained.add(self.store.load("jarvis"))
        self.assertEqual(retained, {first, second})
        # Restore preserves each selected backup and archives the displaced model.
        self.assertEqual(len(list_avatar_model_backups(
            "jarvis", avatar_store=self.store
        )), 4)

    def test_legacy_delete_archives_and_clears_hud_selection(self):
        original = valid_vrm(4)
        self.store.save("jarvis", original)
        self.store.set_hud_enabled("jarvis", True)

        self.assertTrue(self.store.delete("jarvis"))
        self.assertFalse(self.store.has_model("jarvis"))
        self.assertFalse(self.store.hud_enabled("jarvis"))
        backups = list_avatar_model_backups("jarvis", avatar_store=self.store)
        self.assertEqual(len(backups), 1)
        restore_avatar_model_backup(
            "jarvis", backups[0]["backup_id"], avatar_store=self.store
        )
        self.assertEqual(self.store.load("jarvis"), original)

    def test_delete_without_active_model_does_not_remove_existing_backups(self):
        original = valid_vrm(5)
        self.store.save("jarvis", original)
        self.assertTrue(self.store.delete("jarvis"))
        before = list_avatar_model_backups("jarvis", avatar_store=self.store)

        self.assertFalse(self.store.delete("jarvis"))
        after = list_avatar_model_backups("jarvis", avatar_store=self.store)
        self.assertEqual(after, before)

    def test_legacy_save_refuses_to_replace_corrupt_existing_model(self):
        original = valid_vrm(6)
        self.store.save("jarvis", original)
        active_dir = self.store.profile_dir("jarvis")
        (active_dir / "avatar.vrm").write_bytes(b"tampered")

        with self.assertRaises(AvatarModelRestoreError):
            self.store.save("jarvis", valid_vrm(7))

        self.assertEqual((active_dir / "avatar.vrm").read_bytes(), b"tampered")
        self.assertEqual(
            list_avatar_model_backups("jarvis", avatar_store=self.store), []
        )

    def test_legacy_save_and_delete_remain_profile_scoped(self):
        jarvis, edith = valid_vrm(8), valid_vrm(9)
        self.store.save("jarvis", jarvis)
        self.store.save("edith", edith)
        self.store.save("jarvis", valid_vrm(10))
        self.assertEqual(self.store.load("edith"), edith)
        self.assertEqual(
            list_avatar_model_backups("edith", avatar_store=self.store), []
        )
        self.store.delete("jarvis")
        self.assertEqual(self.store.load("edith"), edith)


if __name__ == "__main__":
    unittest.main()
