"""P208.71/P208.79 profile-removal review and confirmed recovery UI regressions."""
import unittest
from pathlib import Path


class ProfileRemovalReviewUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.window = (cls.root / "app/gui/window.py").read_text(encoding="utf-8")

    def test_header_exposes_accessible_removal_review_action(self):
        self.assertIn('setObjectName("profileRemovalReviewButton")', self.window)
        self.assertIn('clicked.connect(self._open_profile_removal_review)', self.window)
        self.assertIn("Review pending assistant profile removals", self.window)

    def test_review_table_remains_read_only_while_recovery_uses_separate_confirmed_action(self):
        self.assertIn('setWindowTitle("Assistant removal recovery review")', self.window)
        self.assertIn("setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)", self.window)
        self.assertIn('setObjectName("profileRemovalRetryButton")', self.window)
        self.assertIn("QMessageBox.question(", self.window)
        self.assertIn("QMessageBox.StandardButton.No,", self.window)

    def test_review_displays_registry_journal_archive_and_quarantine_state(self):
        for text in (
            "Journal state", "Journal IDs", "Archive evidence", "Quarantine",
            "Review status", "Profile ID:", "Quarantine path:", "Validation issue:",
        ):
            self.assertIn(text, self.window)

    def test_review_revalidates_fresh_inventory_before_guarded_recovery(self):
        self.assertIn("list_pending_profile_removals(", self.window)
        self.assertIn("archive_store = self._get_assistant_archive_store()", self.window)
        self.assertIn("archive_store=archive_store", self.window)
        self.assertIn("Archive matches confirm decoded ", self.window)
        self.assertIn("schema and identity only, not cryptographic integrity.", self.window)
        start = self.window.index("    def _open_profile_removal_review")
        end = self.window.index("    def _remove_assistant_profile", start)
        method = self.window[start:end]
        self.assertIn("recovery_retry_preflight(fresh_item, expected)", method)
        self.assertIn("lifecycle.recover_pending_cleanup(", method)
        self.assertIn('expected_journal_fingerprint=fresh_item["journal_fingerprint"]', method)
        self.assertIn("fresh_inventory = list_pending_profile_removals(", method)
        self.assertIn("QTimer.singleShot(0, self._open_profile_removal_review)", method)

    def test_review_shows_platform_cleanup_capability_and_advisory_next_step(self):
        for text in (
            "Recommended next step", "cleanup_capability", "recommended_action_detail",
            "descriptor-safe cleanup capability", "Guidance:",
        ):
            self.assertIn(text, self.window)

    def test_empty_inventory_has_explicit_empty_state(self):
        self.assertIn("No pending assistant profile-removal journals were found.", self.window)


if __name__ == "__main__":
    unittest.main()
