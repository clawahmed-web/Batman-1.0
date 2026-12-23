"""P208.69 injected-failure coverage for profile-removal transaction transitions."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.assistant_profiles import DEFAULTS, Profile, load_profiles, save_profiles
from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry
from core.conversation_archive import ConversationArchiveStore
from core.profile_lifecycle import AssistantProfileLifecycle


class FakeAvatarStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.hud = set()

    def profile_dir(self, profile_id):
        return self.root / profile_id

    def hud_enabled(self, profile_id):
        return profile_id in self.hud

    def set_hud_enabled(self, profile_id, enabled):
        if enabled:
            self.hud.add(profile_id)
        else:
            self.hud.discard(profile_id)


class ProfileRemovalTransitionFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-69-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.profiles_path = self.config / "batman_profiles.json"
        self.profiles = {item.id: item for item in DEFAULTS}
        self.profile = Profile(
            "custom_one", "Custom One", "Failure-injection assistant", "shared_persona"
        )
        self.profiles["custom_one"] = self.profile
        save_profiles(self.profiles_path, self.profiles)

        self.session_store = AssistantSessionStore(
            self.root / "conversations", backup_directory=self.root / "recovery"
        )
        self.registry = AssistantSessionRegistry(
            profile_exists=lambda profile_id: profile_id in self.profiles,
            store=self.session_store,
            restore_profiles=tuple(self.profiles),
        )
        self.archive_store = ConversationArchiveStore(self.root / "archives")
        self.avatar_store = FakeAvatarStore(self.root / "avatars")
        self.avatar_dir = self.avatar_store.profile_dir("custom_one")
        self.avatar_dir.mkdir()
        self.avatar_file = self.avatar_dir / "avatar.vrm"
        self.avatar_file.write_bytes(b"synthetic-owned-avatar")
        self.avatar_store.set_hud_enabled("custom_one", True)
        self.service = AssistantProfileLifecycle(
            profiles_path=self.profiles_path,
            session_registry=self.registry,
            session_store=self.session_store,
            archive_store=self.archive_store,
            avatar_store=self.avatar_store,
        )

    def tearDown(self):
        self.temp.cleanup()

    def remove(self):
        return self.service.remove_custom_profile(
            "custom_one",
            confirmed=True,
            active_profile_id="alfred",
            runtime_quiescent=lambda _profile: True,
            tasks_disposed=lambda _profile: True,
            backups_disposed=lambda _profile, _paths: True,
        )

    def add_conversation(self):
        session = self.registry.create("custom_one", title="Recovery proof")
        return self.registry.append_exchange(
            session.session_id, "custom_one", "Preserve this", "Still preserved."
        )

    def test_hud_stage_failure_rolls_avatar_back_and_clears_journal(self):
        original_set = self.avatar_store.set_hud_enabled
        def fail_disable(profile_id, enabled):
            if enabled is False:
                raise OSError("injected HUD stage failure")
            return original_set(profile_id, enabled)

        with patch.object(self.avatar_store, "set_hud_enabled", side_effect=fail_disable):
            with self.assertRaisesRegex(OSError, "HUD stage failure"):
                self.remove()

        self.assertIn("custom_one", load_profiles(self.profiles_path))
        self.assertEqual(self.avatar_file.read_bytes(), b"synthetic-owned-avatar")
        self.assertTrue(self.avatar_store.hud_enabled("custom_one"))
        self.assertFalse(self.service._journal_path("custom_one").exists())
        self.assertFalse(tuple(self.avatar_store.root.glob(".profile-removal-custom_one-*.pending")))

    def test_cleanup_failure_after_registry_commit_is_recoverable_and_idempotent(self):
        with patch("core.profile_lifecycle._remove_path", side_effect=OSError("injected cleanup failure")):
            result = self.remove()

        self.assertTrue(result["removed"])
        self.assertTrue(result["cleanup_pending"])
        self.assertNotIn("custom_one", load_profiles(self.profiles_path))
        journal = self.service._journal_path("custom_one")
        record = json.loads(journal.read_text(encoding="utf-8"))
        self.assertEqual(record["state"], "registry_removed_cleanup_pending")
        quarantine = Path(record["avatar_quarantine"])
        self.assertTrue(quarantine.is_dir())
        if getattr(shutil.rmtree, "avoids_symlink_attacks", False):
            self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
            self.assertFalse(quarantine.exists())
            self.assertFalse(journal.exists())
            self.assertFalse(self.service.recover_pending_cleanup("custom_one"))
        else:
            with self.assertRaisesRegex(
                OSError, "without descriptor-safe rmtree support"
            ):
                self.service.recover_pending_cleanup("custom_one")
            # Unsupported platforms must retain the exact review evidence.
            self.assertTrue(quarantine.is_dir())
            self.assertTrue(journal.is_file())
            self.assertEqual(
                json.loads(journal.read_text(encoding="utf-8"))["state"],
                "registry_removed_cleanup_pending",
            )

    def test_failure_to_publish_postcommit_journal_preserves_operator_review_state(self):
        original_write = self.service._write_journal
        def fail_after_registry_commit(path, record):
            if record.get("state") == "registry_removed_cleanup_pending":
                raise OSError("injected post-commit journal write failure")
            return original_write(path, record)

        with patch.object(self.service, "_write_journal", side_effect=fail_after_registry_commit):
            with self.assertRaisesRegex(OSError, "post-commit journal"):
                self.remove()

        self.assertNotIn("custom_one", load_profiles(self.profiles_path))
        journal = self.service._journal_path("custom_one")
        record = json.loads(journal.read_text(encoding="utf-8"))
        self.assertEqual(record["state"], "profile_data_staged")
        quarantine = Path(record["avatar_quarantine"])
        self.assertTrue(quarantine.is_dir())
        with self.assertRaisesRegex(RuntimeError, "not committed for cleanup"):
            self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(quarantine.is_dir())
        self.assertTrue(journal.is_file())

    def test_rollback_failure_keeps_journal_and_archived_conversation_for_review(self):
        session = self.add_conversation()
        original_set = self.avatar_store.set_hud_enabled
        def fail_disable(profile_id, enabled):
            if enabled is False:
                raise OSError("injected HUD stage failure")
            return original_set(profile_id, enabled)

        with patch.object(self.avatar_store, "set_hud_enabled", side_effect=fail_disable), \
             patch.object(self.registry, "restore_archived", side_effect=OSError("injected session rollback failure")):
            with self.assertRaisesRegex(RuntimeError, "rollback is incomplete"):
                self.remove()

        self.assertIn("custom_one", load_profiles(self.profiles_path))
        self.assertEqual(self.avatar_file.read_bytes(), b"synthetic-owned-avatar")
        self.assertTrue(self.avatar_store.hud_enabled("custom_one"))
        journal = self.service._journal_path("custom_one")
        record = json.loads(journal.read_text(encoding="utf-8"))
        self.assertEqual(record["state"], "rollback_incomplete")
        self.assertIn("OSError", record["rollback_errors"])
        self.assertEqual(
            self.archive_store.list_archives("custom_one")[0].session,
            session,
        )
        with self.assertRaisesRegex(RuntimeError, "not committed for cleanup"):
            self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(journal.is_file())


if __name__ == "__main__":
    unittest.main()
