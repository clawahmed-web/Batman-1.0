"""P208.78 safe recovery guidance classification tests."""
import unittest
from core.profile_removal_status import recovery_review_guidance


def row(**overrides):
    value = {
        "problem": "",
        "review_status": "committed_cleanup_review",
        "registry_present": False,
        "journal_state": "registry_removed_cleanup_pending",
        "quarantine_status": "present_directory",
    }
    value.update(overrides)
    return value


class RecoveryReviewGuidanceTests(unittest.TestCase):
    def test_present_quarantine_on_capable_runtime_recommends_guarded_retry(self):
        result = recovery_review_guidance(row(), recursive_cleanup_supported=True)
        self.assertEqual(result["cleanup_capability"], "descriptor_safe_recursive_cleanup_available")
        self.assertEqual(result["recommended_action"], "retry_recovery_on_this_platform")
        self.assertIn("not from this read-only screen", result["recommended_action_detail"])

    def test_present_quarantine_on_unsupported_runtime_recommends_retention(self):
        result = recovery_review_guidance(row(), recursive_cleanup_supported=False)
        self.assertEqual(result["cleanup_capability"], "descriptor_safe_recursive_cleanup_unavailable")
        self.assertEqual(result["recommended_action"], "retain_and_retry_on_supported_platform")
        self.assertIn("Keep the journal and data", result["recommended_action_detail"])

    def test_missing_quarantine_recommends_recovery_finalization_not_file_deletion(self):
        result = recovery_review_guidance(row(quarantine_status="missing"), recursive_cleanup_supported=False)
        self.assertEqual(result["recommended_action"], "recovery_can_finalize_missing_quarantine")
        self.assertIn("will not do so", result["recommended_action_detail"])

    def test_registry_present_blocks_committed_cleanup_retry(self):
        result = recovery_review_guidance(row(registry_present=True), recursive_cleanup_supported=True)
        self.assertEqual(result["recommended_action"], "manual_review")
        self.assertIn("still exists in the registry", result["recommended_action_detail"])

    def test_invalid_quarantine_or_journal_problem_requires_manual_review(self):
        invalid = recovery_review_guidance(row(quarantine_status="present_symlink"), recursive_cleanup_supported=True)
        broken = recovery_review_guidance(row(problem="journal_changed_during_inspection"), recursive_cleanup_supported=True)
        self.assertEqual(invalid["recommended_action"], "manual_review")
        self.assertEqual(broken["recommended_action"], "manual_review")

    def test_uninspected_archive_evidence_blocks_retry_guidance(self):
        result = recovery_review_guidance(
            row(review_status="archive_evidence_not_inspected"),
            recursive_cleanup_supported=True,
        )
        self.assertEqual(result["recommended_action"], "manual_review")

    def test_archive_evidence_problem_blocks_automated_retry_guidance(self):
        result = recovery_review_guidance(
            row(review_status="archive_evidence_ambiguous"),
            recursive_cleanup_supported=True,
        )
        self.assertEqual(result["recommended_action"], "manual_review")


if __name__ == "__main__":
    unittest.main()
