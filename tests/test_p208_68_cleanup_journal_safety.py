"""P208.68 fail-closed validation for interrupted profile cleanup journals."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from core.assistant_profiles import DEFAULTS, Profile, save_profiles
from core.profile_lifecycle import AssistantProfileLifecycle


class FakeRegistry:
    def list_sessions(self, **_kwargs):
        return ()

    def delete(self, *_args, **_kwargs):
        return True

    def restore_archived(self, *_args, **_kwargs):
        return None


class FakeSessionStore:
    def delete(self, *_args, **_kwargs):
        return None

    def save(self, *_args, **_kwargs):
        return None


class FakeArchiveStore:
    def archive(self, *_args, **_kwargs):
        raise AssertionError("cleanup recovery must not archive conversations")

    def list_archives(self, **_kwargs):
        return ()


class FakeAvatarStore:
    def __init__(self, root):
        self.root = Path(root)

    def profile_dir(self, profile_id):
        return self.root / profile_id

    def hud_enabled(self, _profile_id):
        return False

    def set_hud_enabled(self, _profile_id, _enabled):
        return None


class CleanupJournalSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-68-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.profiles_path = self.config / "batman_profiles.json"
        profiles = {item.id: item for item in DEFAULTS}
        profiles["custom_one"] = Profile(
            "custom_one", "Custom One", "Test profile", "shared_persona"
        )
        save_profiles(self.profiles_path, profiles)
        self.avatar_root = self.root / "avatars"
        self.avatar_root.mkdir()
        self.service = AssistantProfileLifecycle(
            profiles_path=self.profiles_path,
            session_registry=FakeRegistry(),
            session_store=FakeSessionStore(),
            archive_store=FakeArchiveStore(),
            avatar_store=FakeAvatarStore(self.avatar_root),
        )
        profiles.pop("custom_one")
        save_profiles(self.profiles_path, profiles)
        self.quarantine = self.avatar_root / (
            ".profile-removal-custom_one-" + ("a" * 32) + ".pending"
        )
        self.quarantine.mkdir()
        (self.quarantine / "avatar.vrm").write_bytes(b"staged-avatar")
        self.journal = self.service._journal_path("custom_one")

    def write_record(self, **overrides):
        record = {
            "schema_version": 1,
            "profile_id": "custom_one",
            "state": "registry_removed_cleanup_pending",
            "avatar_quarantine": str(self.quarantine),
        }
        record.update(overrides)
        self.journal.write_text(json.dumps(record), encoding="utf-8")

    def assert_preserved(self):
        self.assertTrue(self.journal.exists())
        self.assertTrue(self.quarantine.is_dir())
        self.assertEqual((self.quarantine / "avatar.vrm").read_bytes(), b"staged-avatar")

    def test_committed_cleanup_journal_removes_only_owned_quarantine(self):
        self.write_record()
        if getattr(shutil.rmtree, "avoids_symlink_attacks", False):
            self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
            self.assertFalse(self.quarantine.exists())
            self.assertFalse(self.journal.exists())
        else:
            with self.assertRaisesRegex(OSError, "without descriptor-safe rmtree support"):
                self.service.recover_pending_cleanup("custom_one")
            self.assert_preserved()

    def test_precommit_journal_state_is_not_treated_as_cleanup_authorization(self):
        self.write_record(state="profile_data_staged")
        with self.assertRaisesRegex(RuntimeError, "not committed for cleanup"):
            self.service.recover_pending_cleanup("custom_one")
        self.assert_preserved()

    def test_boolean_schema_version_is_rejected_as_invalid_integer_version(self):
        self.write_record(schema_version=True)
        with self.assertRaisesRegex(ValueError, "identity is invalid"):
            self.service.recover_pending_cleanup("custom_one")
        self.assert_preserved()

    def test_journal_symlink_is_rejected_without_reading_or_deleting_target(self):
        external = self.root / "external-journal.json"
        external.write_text(json.dumps({
            "schema_version": 1,
            "profile_id": "custom_one",
            "state": "registry_removed_cleanup_pending",
            "avatar_quarantine": str(self.quarantine),
        }), encoding="utf-8")
        try:
            self.journal.symlink_to(external)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(external.is_file())
        self.assertTrue(self.quarantine.is_dir())
        self.assertTrue(self.journal.is_symlink())

    def test_owned_quarantine_symlink_is_unlinked_without_touching_external_target(self):
        external = self.root / "external-avatar"
        external.mkdir()
        (external / "keep.vrm").write_bytes(b"do-not-touch")
        (self.quarantine / "avatar.vrm").unlink()
        self.quarantine.rmdir()
        try:
            self.quarantine.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")
        self.write_record()
        self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
        self.assertFalse(self.quarantine.is_symlink())
        self.assertEqual((external / "keep.vrm").read_bytes(), b"do-not-touch")
        self.assertFalse(self.journal.exists())


if __name__ == "__main__":
    unittest.main()
