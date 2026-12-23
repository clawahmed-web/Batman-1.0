"""P208.70 read-only profile-removal UI outcome classification tests."""
import json
import tempfile
import unittest
from pathlib import Path

from core.profile_removal_status import inspect_profile_removal


class ProfileRemovalStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-70-")
        self.addCleanup(self.temp.cleanup)
        self.journal = Path(self.temp.name) / "removal.pending"

    def write(self, state):
        self.journal.write_text(json.dumps({"state": state}), encoding="utf-8")

    def test_profile_still_present_without_journal_is_failure_not_removed(self):
        result = inspect_profile_removal(True, self.journal)
        self.assertEqual(result["outcome"], "removal_failed_profile_retained")

    def test_profile_absent_without_journal_is_committed(self):
        result = inspect_profile_removal(False, self.journal)
        self.assertEqual(result["outcome"], "removal_committed")
        self.assertEqual(result["journal_path"], "")
        self.assertEqual(result["journal_state"], "")

    def test_profile_absent_and_committed_cleanup_journal_requires_review(self):
        self.write("registry_removed_cleanup_pending")
        result = inspect_profile_removal(False, self.journal)
        self.assertEqual(result["outcome"], "removal_committed_review_required")
        self.assertEqual(result["journal_state"], "registry_removed_cleanup_pending")
        self.assertEqual(result["journal_path"], str(self.journal))

    def test_profile_absent_with_precommit_journal_is_not_misreported_as_failure(self):
        self.write("profile_data_staged")
        result = inspect_profile_removal(False, self.journal)
        self.assertEqual(result["outcome"], "removal_committed_review_required")
        self.assertEqual(result["journal_state"], "profile_data_staged")

    def test_profile_present_with_incomplete_rollback_requires_review(self):
        self.write("rollback_incomplete")
        result = inspect_profile_removal(True, self.journal)
        self.assertEqual(result["outcome"], "rollback_review_required")

    def test_symlink_journal_is_reported_without_following_it(self):
        target = Path(self.temp.name) / "external.json"
        target.write_text('{"state":"rollback_incomplete"}', encoding="utf-8")
        self.journal.symlink_to(target)
        result = inspect_profile_removal(False, self.journal)
        self.assertEqual(result["outcome"], "removal_committed_review_required")
        self.assertEqual(result["journal_problem"], "journal_symlink")
        self.assertEqual(target.read_text(encoding="utf-8"), '{"state":"rollback_incomplete"}')

    def test_malformed_journal_is_visible_as_review_not_silently_ignored(self):
        self.journal.write_text("{broken", encoding="utf-8")
        result = inspect_profile_removal(False, self.journal)
        self.assertEqual(result["outcome"], "removal_committed_review_required")
        self.assertEqual(result["journal_problem"], "journal_unreadable")


if __name__ == "__main__":
    unittest.main()
