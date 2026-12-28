"""P208.67 real profile-removal and retained-avatar-archive integration."""
import json
import struct
import tempfile
import unittest
from pathlib import Path

from core.assistant_profiles import DEFAULTS, Profile, load_profiles, save_profiles
from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry
from core.conversation_archive import ConversationArchiveStore
from core.avatar_model_restore import import_vrm_model
from core.avatar_model_store import AvatarModelStore
from core.avatar_backup_archive import (
    list_retained_avatar_backups,
    restore_retained_avatar_backup,
)
from core.profile_lifecycle import AssistantProfileLifecycle


def valid_vrm(marker):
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
        b"glTF" + struct.pack("<II", 2, total)
        + struct.pack("<II", len(chunk), 0x4E4F534A) + chunk
    )


class ProfileAvatarArchiveIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-67-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.profiles_path = self.config / "batman_profiles.json"

        self.profiles = {profile.id: profile for profile in DEFAULTS}
        self.custom = Profile(
            "custom_one", "Custom One", "Integration-test assistant", "shared_persona"
        )
        self.profiles[self.custom.id] = self.custom
        save_profiles(self.profiles_path, self.profiles)

        self.session_store = AssistantSessionStore(
            self.root / "conversations", backup_directory=self.root / "recovery"
        )
        self.profile_map = dict(self.profiles)
        self.registry = AssistantSessionRegistry(
            profile_exists=lambda profile_id: profile_id in self.profile_map,
            store=self.session_store,
            restore_profiles=tuple(self.profile_map),
        )
        self.archive_store = ConversationArchiveStore(self.root / "conversation-archives")
        self.avatar_store = AvatarModelStore(
            self.root / "avatars" / "models",
            allowed_profiles=self.profile_map.keys(),
        )
        self.lifecycle = AssistantProfileLifecycle(
            profiles_path=self.profiles_path,
            session_registry=self.registry,
            session_store=self.session_store,
            archive_store=self.archive_store,
            avatar_store=self.avatar_store,
        )

        self.original_model = valid_vrm(1)
        self.replacement_model = valid_vrm(2)
        self.avatar_store.save("custom_one", self.original_model)
        self.source = self.root / "replacement.vrm"
        self.source.write_bytes(self.replacement_model)
        imported = import_vrm_model(
            self.source, "custom_one", avatar_store=self.avatar_store,
            replace_existing=True,
        )
        self.backup_id = imported["backup_id"]
        self.avatar_store.set_hud_enabled("custom_one", True)

    def remove_custom_profile(self):
        return self.lifecycle.remove_custom_profile(
            "custom_one",
            confirmed=True,
            active_profile_id="alfred",
            runtime_quiescent=lambda _profile_id: True,
            tasks_disposed=lambda _profile_id: True,
            backups_disposed=lambda _profile_id, _paths: True,
        )

    def test_removed_profile_backup_remains_listable_and_restorable_after_same_id_reactivation(self):
        result = self.remove_custom_profile()
        self.assertTrue(result["removed"])
        self.assertFalse(self.avatar_store.profile_dir("custom_one").exists())

        backup_path = (
            self.avatar_store.root / ".backups" / "custom_one"
            / self.backup_id / "avatar.vrm"
        )
        self.assertTrue(backup_path.is_file())
        self.assertEqual(backup_path.read_bytes(), self.original_model)

        remaining = load_profiles(self.profiles_path)
        inventory = list_retained_avatar_backups(
            avatar_store=self.avatar_store, active_profile_ids=remaining.keys()
        )
        record = next(item for item in inventory if item["backup_id"] == self.backup_id)
        self.assertEqual(record["profile_id"], "custom_one")
        self.assertFalse(record["profile_active"])

        with self.assertRaisesRegex(ValueError, "original assistant identity"):
            restore_retained_avatar_backup(
                "custom_one", self.backup_id,
                avatar_store=self.avatar_store, active_profile_ids=remaining.keys(),
            )

        remaining["custom_one"] = self.custom
        save_profiles(self.profiles_path, remaining)
        reactivated = load_profiles(self.profiles_path)
        restored = restore_retained_avatar_backup(
            "custom_one", self.backup_id,
            avatar_store=self.avatar_store, active_profile_ids=reactivated.keys(),
        )
        self.assertEqual(restored["restored_backup_id"], self.backup_id)
        self.assertEqual(self.avatar_store.load("custom_one"), self.original_model)

    def test_retained_backup_cannot_be_reassigned_to_another_assistant(self):
        self.remove_custom_profile()
        active_ids = load_profiles(self.profiles_path).keys()
        with self.assertRaises(ValueError):
            restore_retained_avatar_backup(
                "edith", self.backup_id,
                avatar_store=self.avatar_store, active_profile_ids=active_ids,
            )
        backup_path = (
            self.avatar_store.root / ".backups" / "custom_one"
            / self.backup_id / "avatar.vrm"
        )
        self.assertTrue(backup_path.is_file())
        self.assertEqual(backup_path.read_bytes(), self.original_model)
        self.assertFalse(self.avatar_store.profile_dir("edith").exists())


if __name__ == "__main__":
    unittest.main()
