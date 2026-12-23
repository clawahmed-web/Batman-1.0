"""P208.74 deterministic race injection for profile-removal path review."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core.profile_removal_status as removal_status
from core.profile_removal_status import list_pending_profile_removals


class ProfileRemovalPathRaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-74-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.profiles = self.config / "batman_profiles.json"
        self.profiles.write_text("{}", encoding="utf-8")
        self.avatars = self.config / "avatars" / "models"
        self.avatars.mkdir(parents=True)
        self.journal = self.config / ".profile-removal-custom.json"
        self.quarantine = self.avatars / (
            ".profile-removal-custom-" + ("b" * 32) + ".pending"
        )
        self.quarantine.mkdir()
        self.record = {
            "schema_version": 1,
            "profile_id": "custom",
            "display_name": "Custom Assistant",
            "state": "registry_removed_cleanup_pending",
            "archived_session_ids": [],
            "avatar_quarantine": str(self.quarantine),
        }
        self.journal.write_text(json.dumps(self.record), encoding="utf-8")

    def scan(self, *, avatars=None):
        return list_pending_profile_removals(
            self.profiles,
            avatars or self.avatars,
            (),
        )

    def test_journal_chain_change_after_enumeration_blocks_journal_stat(self):
        original_lstat = Path.lstat
        journal_stat_calls = []

        def tracked_lstat(path):
            if path == self.journal:
                journal_stat_calls.append(str(path))
            return original_lstat(path)

        # Calls 1 and 2 validate the chain around enumeration. Call 3 is
        # the per-entry check immediately before journal.lstat().
        with patch.object(
            removal_status,
            "_directory_chain_unchanged",
            side_effect=[True, True, False],
        ), patch.object(Path, "lstat", tracked_lstat):
            result = self.scan()

        item = result["items"][0]
        self.assertEqual(journal_stat_calls, [])
        self.assertEqual(item["problem"], "journal_directory_changed_during_inspection")
        self.assertEqual(item["journal_review_status"], "manual_review_required")
        self.assertEqual(item["review_status"], "manual_review_required")
        self.assertEqual(json.loads(self.journal.read_text(encoding="utf-8")), self.record)

    def test_journal_chain_change_after_decode_is_classified_for_manual_review(self):
        # Calls 1-3 cover pre/post enumeration and the per-entry guard;
        # call 4 is the post-decode chain verification.
        with patch.object(
            removal_status,
            "_directory_chain_unchanged",
            side_effect=[True, True, True, False],
        ):
            result = self.scan()

        item = result["items"][0]
        self.assertEqual(item["problem"], "journal_unreadable_or_invalid")
        self.assertEqual(item["journal_review_status"], "manual_review_required")
        self.assertEqual(item["review_status"], "manual_review_required")
        self.assertEqual(json.loads(self.journal.read_text(encoding="utf-8")), self.record)

    def test_avatar_chain_change_before_quarantine_inspection_skips_entry_stat(self):
        original_lstat = Path.lstat
        quarantine_stat_calls = []

        def tracked_lstat(path):
            if path == self.quarantine:
                quarantine_stat_calls.append(str(path))
            return original_lstat(path)

        # Journal chain: calls 1-4. Avatar chain: call 5 validates the
        # recorded path; call 6 is the final guard before quarantine.lstat().
        with patch.object(
            removal_status,
            "_directory_chain_unchanged",
            side_effect=[True, True, True, True, True, False],
        ), patch.object(Path, "lstat", tracked_lstat):
            result = self.scan()

        item = result["items"][0]
        self.assertEqual(quarantine_stat_calls, [])
        self.assertEqual(item["quarantine_status"], "path_invalid")
        self.assertEqual(item["problem"], "quarantine_root_changed_during_inspection")
        self.assertTrue(self.quarantine.is_dir())
        self.assertEqual(json.loads(self.journal.read_text(encoding="utf-8")), self.record)

    def test_avatar_chain_change_at_final_guard_is_fail_closed(self):
        # Calls 1-4 validate the journal chain, 5 validates the avatar
        # chain before path comparison, 6 is the pre-lstat guard.
        # This variant changes the chain at the path-validation checkpoint.
        with patch.object(
            removal_status,
            "_directory_chain_unchanged",
            side_effect=[True, True, True, True, False],
        ):
            result = self.scan()

        item = result["items"][0]
        self.assertEqual(item["quarantine_status"], "path_invalid")
        self.assertEqual(item["problem"], "quarantine_root_or_path_unsafe")
        self.assertTrue(self.quarantine.is_dir())

    def test_parent_swap_between_journal_stat_and_open_never_decodes_outside_file(self):
        outside = self.root / "outside"
        outside.mkdir()
        outside_journal = outside / self.journal.name
        outside_record = dict(self.record, display_name="OUTSIDE_SENTINEL")
        outside_journal.write_text(json.dumps(outside_record), encoding="utf-8")
        moved_config = self.root / "config-original"
        original_open = removal_status.os.open
        fdopen_calls = []

        def race_open(path, flags, *args, **kwargs):
            if Path(path) == self.journal:
                self.config.rename(moved_config)
                try:
                    self.config.symlink_to(outside, target_is_directory=True)
                except (OSError, NotImplementedError) as exc:
                    self.skipTest(f"Directory symlink creation unavailable: {exc}")
            return original_open(path, flags, *args, **kwargs)

        original_fdopen = removal_status.os.fdopen

        def tracked_fdopen(*args, **kwargs):
            fdopen_calls.append(args[0] if args else None)
            return original_fdopen(*args, **kwargs)

        with patch.object(removal_status.os, "open", side_effect=race_open), patch.object(
            removal_status.os, "fdopen", side_effect=tracked_fdopen
        ):
            result = self.scan()

        item = result["items"][0]
        self.assertEqual(fdopen_calls, [])
        self.assertEqual(item["journal_review_status"], "manual_review_required")
        self.assertEqual(item["review_status"], "manual_review_required")
        self.assertNotEqual(item["display_name"], "OUTSIDE_SENTINEL")
        self.assertEqual(
            json.loads(outside_journal.read_text(encoding="utf-8"))["display_name"],
            "OUTSIDE_SENTINEL",
        )
        self.assertTrue(moved_config.is_dir())
        self.assertTrue(self.config.is_symlink())

    def test_no_journal_or_quarantine_content_changes_after_injected_races(self):
        journal_before = self.journal.read_bytes()
        quarantine_children_before = sorted(p.name for p in self.quarantine.iterdir())
        with patch.object(
            removal_status,
            "_directory_chain_unchanged",
            side_effect=[True, True, False],
        ):
            self.scan()
        self.assertEqual(self.journal.read_bytes(), journal_before)
        self.assertEqual(
            sorted(p.name for p in self.quarantine.iterdir()),
            quarantine_children_before,
        )


if __name__ == "__main__":
    unittest.main()
