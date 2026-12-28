"""P208.77 recovery retry and evidence-retention contract tests."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core.profile_lifecycle as lifecycle
from core.assistant_profiles import DEFAULTS, Profile, save_profiles
from core.profile_lifecycle import AssistantProfileLifecycle


class _Registry:
    def list_sessions(self, **_kwargs):
        return ()
    def delete(self, *_args, **_kwargs):
        return True
    def restore_archived(self, *_args, **_kwargs):
        return None


class _SessionStore:
    def delete(self, *_args, **_kwargs):
        return None
    def save(self, *_args, **_kwargs):
        return None


class _ArchiveStore:
    def archive(self, *_args, **_kwargs):
        raise AssertionError("recovery must not archive")
    def list_archives(self, **_kwargs):
        return ()


class _AvatarStore:
    def __init__(self, root):
        self.root = Path(root)
    def profile_dir(self, profile_id):
        return self.root / profile_id
    def hud_enabled(self, _profile_id):
        return False
    def set_hud_enabled(self, _profile_id, _enabled):
        return None


class ProfileRemovalRecoveryRetryContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-77-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        config = self.root / "config"
        config.mkdir()
        profiles = {item.id: item for item in DEFAULTS}
        profiles["custom_one"] = Profile(
            "custom_one", "Custom One", "Test profile", "shared_persona"
        )
        self.profiles_path = config / "batman_profiles.json"
        save_profiles(self.profiles_path, profiles)
        self.avatar_root = self.root / "avatars"
        self.avatar_root.mkdir()
        self.service = AssistantProfileLifecycle(
            profiles_path=self.profiles_path,
            session_registry=_Registry(),
            session_store=_SessionStore(),
            archive_store=_ArchiveStore(),
            avatar_store=_AvatarStore(self.avatar_root),
        )
        profiles.pop("custom_one")
        save_profiles(self.profiles_path, profiles)
        self.quarantine = self.avatar_root / (
            ".profile-removal-custom_one-" + ("d" * 32) + ".pending"
        )
        self.quarantine.mkdir()
        (self.quarantine / "avatar.vrm").write_bytes(b"staged-avatar")
        self.journal = self.service._journal_path("custom_one")
        self.record = {
            "schema_version": 1,
            "profile_id": "custom_one",
            "state": "registry_removed_cleanup_pending",
            "avatar_quarantine": str(self.quarantine),
        }
        self.write_record()

    def write_record(self):
        self.journal.write_text(json.dumps(self.record), encoding="utf-8")


    def test_confirmed_journal_fingerprint_mismatch_blocks_cleanup(self):
        confirmed = hashlib.sha256(
            json.dumps(self.record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        self.record["display_name"] = "Changed after confirmation"
        self.write_record()
        with self.assertRaisesRegex(RuntimeError, "changed after the review confirmation"):
            self.service.recover_pending_cleanup(
                "custom_one", expected_journal_fingerprint=confirmed
            )
        self.assertTrue(self.journal.is_file())
        self.assertTrue(self.quarantine.is_dir())
        self.assertEqual((self.quarantine / "avatar.vrm").read_bytes(), b"staged-avatar")

    def test_unsupported_platform_repeated_attempts_preserve_all_recovery_evidence(self):
        with patch.object(lifecycle.shutil.rmtree, "avoids_symlink_attacks", False, create=True):
            for _ in range(2):
                with self.assertRaisesRegex(OSError, "without descriptor-safe rmtree support"):
                    self.service.recover_pending_cleanup("custom_one")
                self.assertTrue(self.journal.is_file())
                self.assertTrue(self.quarantine.is_dir())
                self.assertEqual((self.quarantine / "avatar.vrm").read_bytes(), b"staged-avatar")

    def test_cleanup_error_keeps_journal_and_quarantine_for_retry(self):
        with patch("core.profile_lifecycle.shutil.rmtree", side_effect=PermissionError("busy")) as mocked:
            mocked.avoids_symlink_attacks = True
            with self.assertRaisesRegex(PermissionError, "busy"):
                self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(self.journal.is_file())
        self.assertTrue(self.quarantine.is_dir())
        self.assertEqual((self.quarantine / "avatar.vrm").read_bytes(), b"staged-avatar")

    def test_missing_quarantine_completes_committed_recovery_and_is_idempotent(self):
        (self.quarantine / "avatar.vrm").unlink()
        self.quarantine.rmdir()
        self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.service.recover_pending_cleanup("custom_one"))

    def test_retry_after_transient_cleanup_error_succeeds_when_capability_exists(self):
        if not getattr(lifecycle.shutil.rmtree, "avoids_symlink_attacks", False):
            self.skipTest("Descriptor-safe recursive rmtree is unavailable on this platform")
        with patch("core.profile_lifecycle.shutil.rmtree", side_effect=PermissionError("transient")) as mocked:
            mocked.avoids_symlink_attacks = True
            with self.assertRaises(PermissionError):
                self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(self.journal.is_file())
        self.assertTrue(self.quarantine.is_dir())

        self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.quarantine.exists())


if __name__ == "__main__":
    unittest.main()
