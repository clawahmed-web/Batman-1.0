"""P208.71 read-only pending profile-removal journal inventory tests."""
import json
import tempfile
import unittest
from pathlib import Path

from core.profile_removal_status import list_pending_profile_removals


class PendingRemovalJournalInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-71-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.profiles = self.config / "batman_profiles.json"
        self.profiles.write_text("{}", encoding="utf-8")
        self.avatars = self.config / "avatars" / "models"
        self.avatars.mkdir(parents=True)
        self.journal = self.config / ".profile-removal-custom.json"

    def write(self, *, profile_id="custom", state="registry_removed_cleanup_pending",
              quarantine=None, schema_version=1):
        record = {
            "schema_version": schema_version,
            "profile_id": profile_id,
            "display_name": "Custom Assistant",
            "state": state,
            "archived_session_ids": ["session-a", "session-b"],
            "avatar_quarantine": str(quarantine) if quarantine is not None else None,
        }
        self.journal.write_text(json.dumps(record), encoding="utf-8")

    def scan(self, registered=()):
        return list_pending_profile_removals(self.profiles, self.avatars, registered)

    def test_committed_journal_and_existing_quarantine_are_reported_read_only(self):
        quarantine = self.avatars / (".profile-removal-custom-" + ("a" * 32) + ".pending")
        quarantine.mkdir()
        self.write(quarantine=quarantine)
        before = self.journal.read_bytes()
        result = self.scan()
        self.assertEqual(result["scan_problem"], "")
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["journal_review_status"], "committed_cleanup_review")
        self.assertEqual(item["review_status"], "archive_evidence_not_inspected")
        self.assertEqual(item["journal_state"], "registry_removed_cleanup_pending")
        self.assertEqual(item["archived_conversation_count"], 2)
        self.assertEqual(item["quarantine_status"], "present_directory")
        self.assertEqual(item["quarantine_path"], str(quarantine))
        self.assertEqual(self.journal.read_bytes(), before)
        self.assertTrue(quarantine.is_dir())

    def test_rollback_incomplete_with_registered_profile_is_flagged(self):
        self.write(state="rollback_incomplete")
        item = self.scan(registered={"custom"})["items"][0]
        self.assertTrue(item["registry_present"])
        self.assertEqual(item["journal_review_status"], "rollback_review")
        self.assertEqual(item["review_status"], "archive_evidence_not_inspected")

    def test_precommit_journal_with_absent_profile_is_not_auto_resolved(self):
        self.write(state="profile_data_staged")
        item = self.scan()["items"][0]
        self.assertFalse(item["registry_present"])
        self.assertEqual(item["journal_review_status"], "state_review_required")
        self.assertEqual(item["review_status"], "archive_evidence_not_inspected")

    def test_symlink_journal_is_listed_but_never_followed(self):
        target = self.root / "external.json"
        target.write_text(json.dumps({"state": "registry_removed_cleanup_pending"}), encoding="utf-8")
        self.journal.symlink_to(target)
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_not_regular_file")
        self.assertEqual(item["review_status"], "manual_review_required")
        self.assertEqual(target.read_text(encoding="utf-8"), json.dumps({"state": "registry_removed_cleanup_pending"}))

    def test_wrong_schema_version_type_is_rejected(self):
        self.write(schema_version=True)
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_unreadable_or_invalid")

    def test_journal_profile_identity_must_match_filename(self):
        self.write(profile_id="other")
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_unreadable_or_invalid")

    def test_unknown_state_is_not_presented_as_actionable(self):
        self.write(state="cleanup_now")
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_unreadable_or_invalid")

    def test_quarantine_outside_owned_avatar_root_is_rejected(self):
        outside = self.root / f".profile-removal-custom-{'b' * 32}.pending"
        outside.mkdir()
        self.write(quarantine=outside)
        item = self.scan()["items"][0]
        self.assertEqual(item["quarantine_status"], "path_invalid")
        self.assertEqual(item["problem"], "quarantine_root_or_path_unsafe")
        self.assertTrue(outside.is_dir())

    def test_quarantine_symlink_is_reported_without_following_target(self):
        target = self.root / "outside-target"
        target.mkdir()
        quarantine = self.avatars / f".profile-removal-custom-{'c' * 32}.pending"
        quarantine.symlink_to(target, target_is_directory=True)
        self.write(quarantine=quarantine)
        item = self.scan()["items"][0]
        self.assertEqual(item["quarantine_status"], "present_symlink")
        self.assertTrue(target.is_dir())

    def test_unhashable_state_is_rejected_as_invalid(self):
        self.write(state=[])
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_unreadable_or_invalid")

    def test_duplicate_archived_session_ids_are_not_counted_as_verified_inventory(self):
        record = {
            "schema_version": 1,
            "profile_id": "custom",
            "display_name": "Custom Assistant",
            "state": "registry_removed_cleanup_pending",
            "archived_session_ids": ["same", "same"],
            "avatar_quarantine": None,
        }
        self.journal.write_text(json.dumps(record), encoding="utf-8")
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_unreadable_or_invalid")

    def test_oversized_journal_is_rejected_before_json_parse(self):
        self.journal.write_text(" " * (1024 * 1024 + 1), encoding="utf-8")
        item = self.scan()["items"][0]
        self.assertEqual(item["problem"], "journal_too_large")

    def test_symlinked_avatar_root_blocks_quarantine_path_inspection(self):
        real_root = self.config / "real-avatar-root"
        self.avatars.rename(real_root)
        try:
            self.avatars.symlink_to(real_root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlink unavailable: {exc}")
        quarantine = self.avatars / f".profile-removal-custom-{'e' * 32}.pending"
        record = {
            "schema_version": 1,
            "profile_id": "custom",
            "display_name": "Custom Assistant",
            "state": "registry_removed_cleanup_pending",
            "archived_session_ids": [],
            "avatar_quarantine": str(quarantine),
        }
        self.journal.write_text(json.dumps(record), encoding="utf-8")
        item = self.scan()["items"][0]
        self.assertEqual(item["quarantine_status"], "path_invalid")
        self.assertEqual(item["problem"], "quarantine_root_or_path_unsafe")
        self.assertTrue(real_root.is_dir())

    def test_hyphenated_profile_id_quarantine_is_recognized(self):
        profile_id = "my-assistant"
        journal = self.config / f".profile-removal-{profile_id}.json"
        quarantine = self.avatars / f".profile-removal-{profile_id}-{'d' * 32}.pending"
        quarantine.mkdir()
        record = {
            "schema_version": 1,
            "profile_id": profile_id,
            "display_name": "My Assistant",
            "state": "registry_removed_cleanup_pending",
            "archived_session_ids": [],
            "avatar_quarantine": str(quarantine),
        }
        journal.write_text(json.dumps(record), encoding="utf-8")
        item = self.scan()["items"][0]
        self.assertEqual(item["profile_id"], profile_id)
        self.assertEqual(item["quarantine_status"], "present_directory")

    def test_unrelated_files_are_ignored(self):
        (self.config / ".profile-removal-not-valid!.json").write_text("{}", encoding="utf-8")
        (self.config / "other.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.scan()["items"], [])

    def test_missing_journal_directory_is_empty_not_an_error(self):
        missing_profiles = self.root / "missing-config" / "batman_profiles.json"
        result = list_pending_profile_removals(missing_profiles, self.avatars, ())
        self.assertEqual(result, {"items": [], "scan_problem": ""})


if __name__ == "__main__":
    unittest.main()
