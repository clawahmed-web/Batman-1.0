"""P208.79 confirmed-recovery preflight tests."""
import unittest
from core.profile_removal_status import recovery_retry_preflight


def eligible(**changes):
    item = {
        "profile_id": "custom_one",
        "journal_path": "/cfg/.profile-removal-custom_one.json",
        "journal_fingerprint": "a" * 64,
        "journal_state": "registry_removed_cleanup_pending",
        "quarantine_path": "/avatars/.profile-removal-custom_one-" + "a" * 32 + ".pending",
        "quarantine_status": "present_directory",
        "archive_evidence_status": "verified",
        "archive_verified_count": 2,
        "archive_missing_count": 0,
        "archive_ambiguous_count": 0,
        "archived_conversation_count": 2,
        "registry_present": False,
        "problem": "",
        "review_status": "committed_cleanup_review",
        "cleanup_capability": "descriptor_safe_recursive_cleanup_available",
        "recommended_action": "retry_recovery_on_this_platform",
    }
    item.update(changes)
    return item


def snapshot(item):
    keys = (
        "profile_id", "journal_path", "journal_fingerprint", "journal_state", "quarantine_path",
        "quarantine_status", "archive_evidence_status",
        "archive_verified_count", "archive_missing_count", "archive_ambiguous_count",
        "archived_conversation_count", "registry_present",
    )
    return {key: item[key] for key in keys}


class RecoveryRetryPreflightTests(unittest.TestCase):
    def test_fresh_verified_quarantine_row_is_eligible(self):
        item = eligible()
        self.assertEqual(
            recovery_retry_preflight(item, snapshot(item)),
            {"allowed": True, "reason": "fresh_review_matches"},
        )

    def test_missing_quarantine_can_finalize_without_recursive_delete(self):
        item = eligible(
            quarantine_status="missing",
            cleanup_capability="descriptor_safe_recursive_cleanup_unavailable",
            recommended_action="recovery_can_finalize_missing_quarantine",
        )
        self.assertTrue(recovery_retry_preflight(item, snapshot(item))["allowed"])

    def test_stale_journal_path_or_quarantine_snapshot_is_rejected(self):
        item = eligible()
        expected = snapshot(item)
        item["journal_path"] += ".replaced"
        self.assertEqual(recovery_retry_preflight(item, expected)["reason"], "review_state_changed")

    def test_registry_returning_or_journal_state_changing_is_rejected(self):
        item = eligible(registry_present=True)
        self.assertFalse(recovery_retry_preflight(item, snapshot(item))["allowed"])
        item = eligible(journal_state="rollback_incomplete")
        self.assertFalse(recovery_retry_preflight(item, snapshot(item))["allowed"])

    def test_archive_evidence_must_be_verified(self):
        item = eligible(archive_evidence_status="partial")
        self.assertEqual(recovery_retry_preflight(item, snapshot(item))["reason"], "archive_evidence_not_verified")

    def test_unsupported_runtime_and_manual_review_rows_are_rejected(self):
        item = eligible(
            cleanup_capability="descriptor_safe_recursive_cleanup_unavailable",
            recommended_action="retain_and_retry_on_supported_platform",
        )
        result = recovery_retry_preflight(item, snapshot(item))
        self.assertFalse(result["allowed"])
        self.assertEqual(result["reason"], "manual_review_required")
        item = eligible(recommended_action="manual_review")
        self.assertFalse(recovery_retry_preflight(item, snapshot(item))["allowed"])

    def test_confirmation_snapshot_must_match_journal_fingerprint_and_archive_counts(self):
        item = eligible()
        expected = snapshot(item)
        item["journal_fingerprint"] = "b" * 64
        self.assertEqual(recovery_retry_preflight(item, expected)["reason"], "review_state_changed")
        item = eligible()
        expected = snapshot(item)
        item["archive_verified_count"] = 1
        self.assertEqual(recovery_retry_preflight(item, expected)["reason"], "review_state_changed")

    def test_confirmation_snapshot_must_include_same_profile_and_archive_count(self):
        item = eligible()
        expected = snapshot(item)
        expected["archived_conversation_count"] = 99
        self.assertEqual(recovery_retry_preflight(item, expected)["reason"], "review_state_changed")


if __name__ == "__main__":
    unittest.main()
