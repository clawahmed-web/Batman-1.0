"""P208.75 no-follow recovery journal reads and quarantine path checks."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core.path_safety as path_safety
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


class ProfileRemovalRecoveryPathSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-75-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        profiles = {item.id: item for item in DEFAULTS}
        profiles["custom_one"] = Profile(
            "custom_one", "Custom One", "Test profile", "shared_persona"
        )
        self.profiles_path = self.config / "batman_profiles.json"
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
            ".profile-removal-custom_one-" + ("c" * 32) + ".pending"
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

    def test_parent_swap_between_journal_lstat_and_open_blocks_decode(self):
        outside = self.root / "outside"
        outside.mkdir()
        outside_journal = outside / self.journal.name
        outside_record = dict(self.record, display_name="OUTSIDE_SENTINEL")
        outside_journal.write_text(json.dumps(outside_record), encoding="utf-8")
        moved_config = self.root / "config-original"
        original_open = path_safety.os.open
        fdopen_calls = []

        def race_open(path, flags, *args, **kwargs):
            if Path(path) == self.journal:
                self.config.rename(moved_config)
                try:
                    self.config.symlink_to(outside, target_is_directory=True)
                except (OSError, NotImplementedError) as exc:
                    self.skipTest(f"Directory symlink creation unavailable: {exc}")
            return original_open(path, flags, *args, **kwargs)

        original_fdopen = path_safety.os.fdopen

        def tracked_fdopen(*args, **kwargs):
            fdopen_calls.append(args[0] if args else None)
            return original_fdopen(*args, **kwargs)

        with patch.object(path_safety.os, "open", side_effect=race_open), patch.object(
            path_safety.os, "fdopen", side_effect=tracked_fdopen
        ):
            with self.assertRaisesRegex(RuntimeError, "journal is unreadable"):
                self.service.recover_pending_cleanup("custom_one")

        self.assertEqual(fdopen_calls, [])
        self.assertEqual(
            json.loads(outside_journal.read_text(encoding="utf-8"))["display_name"],
            "OUTSIDE_SENTINEL",
        )
        self.assertTrue(self.quarantine.is_dir())
        self.assertTrue(moved_config.is_dir())

    def test_symlinked_journal_parent_is_rejected_before_open(self):
        outside = self.root / "outside-config"
        outside.mkdir()
        outside_journal = outside / self.journal.name
        outside_journal.write_text(json.dumps(self.record), encoding="utf-8")
        moved_config = self.root / "config-original"
        self.config.rename(moved_config)
        try:
            self.config.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Directory symlink creation unavailable: {exc}")
        with patch.object(path_safety.os, "open", side_effect=AssertionError("must not open")):
            with self.assertRaisesRegex(RuntimeError, "journal is unreadable"):
                self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(outside_journal.is_file())
        self.assertTrue(self.quarantine.is_dir())
        self.assertTrue(moved_config.is_dir())

    def test_symlinked_avatar_root_is_rejected_without_removing_quarantine(self):
        moved_root = self.root / "avatars-original"
        self.avatar_root.rename(moved_root)
        try:
            self.avatar_root.symlink_to(moved_root, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Directory symlink creation unavailable: {exc}")
        with self.assertRaisesRegex(ValueError, "outside its owned quarantine"):
            self.service.recover_pending_cleanup("custom_one")
        self.assertTrue((moved_root / self.quarantine.name).is_dir())
        self.assertTrue((moved_root / self.quarantine.name / "avatar.vrm").is_file())
        self.assertTrue(self.journal.is_file())

    def test_final_quarantine_entry_swap_to_symlink_unlinks_link_not_target(self):
        external = self.root / "external-avatar"
        external.mkdir()
        (external / "keep.vrm").write_bytes(b"external-data")
        original_remove = __import__("core.profile_lifecycle", fromlist=["_remove_path"])._remove_path

        def replace_with_symlink(path):
            moved = self.root / "quarantine-original"
            path.rename(moved)
            try:
                path.symlink_to(external, target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Directory symlink creation unavailable: {exc}")
            return original_remove(path)

        with patch("core.profile_lifecycle._remove_path", side_effect=replace_with_symlink):
            self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
        self.assertFalse(self.quarantine.is_symlink())
        self.assertEqual((external / "keep.vrm").read_bytes(), b"external-data")
        self.assertTrue((self.root / "quarantine-original" / "avatar.vrm").is_file())
        self.assertFalse(self.journal.exists())

    def test_oversized_recovery_journal_is_rejected_before_decode(self):
        self.journal.write_bytes(b" " * (1024 * 1024 + 1))
        with self.assertRaisesRegex(RuntimeError, "journal is unreadable"):
            self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(self.quarantine.is_dir())


if __name__ == "__main__":
    unittest.main()
