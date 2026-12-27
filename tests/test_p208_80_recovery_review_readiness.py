"""P208.80 recovery-review readiness and interaction wiring regressions."""
import unittest
from pathlib import Path


class RecoveryReviewReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.window = (cls.root / "app/gui/window.py").read_text(encoding="utf-8")
        start = cls.window.index("    def _open_profile_removal_review")
        end = cls.window.index("    def _remove_assistant_profile", start)
        cls.review = cls.window[start:end]

    def test_archive_store_is_initialized_before_initial_inventory_when_sessions_are_ready(self):
        initialize = self.review.index("archive_store = self._get_assistant_archive_store()")
        scan = self.review.index("inventory = list_pending_profile_removals(")
        self.assertLess(initialize, scan)
        self.assertIn("self._assistant_session_registry is not None", self.review)
        self.assertIn("self._assistant_session_store is not None", self.review)
        self.assertIn('archive_store=archive_store', self.review)

    def test_missing_archive_setup_keeps_review_read_only_and_visible(self):
        self.assertIn("except RuntimeError:", self.review)
        self.assertIn("archive_store = None", self.review)
        self.assertIn("Archive evidence is not verified.", self.review)
        self.assertIn("No cleanup is available.", self.review)

    def test_retry_status_explains_uninitialized_session_and_archive_dependencies(self):
        self.assertIn('setObjectName("profileRemovalRetryStatus")', self.review)
        self.assertIn("Open Conversations first to initialize the session and recovery stores.", self.review)
        self.assertIn("Check the configured Archive folder", self.review)
        self.assertIn("setAccessibleName(\"Recovery retry availability\")", self.review)

    def test_keyboard_and_mouse_selection_both_refresh_retry_availability(self):
        self.assertIn("table.cellClicked.connect(update_retry_availability)", self.review)
        self.assertIn("table.currentCellChanged.connect(", self.review)
        self.assertIn("update_retry_availability(current_row, _current_column)", self.review)

    def test_retry_stays_gated_by_fresh_snapshot_and_explicit_no_default_confirmation(self):
        self.assertIn('setEnabled(False)', self.review)
        self.assertIn('recovery_retry_preflight(item, selected_snapshot(item))', self.review)
        self.assertIn('recovery_retry_preflight(fresh_item, expected)', self.review)
        self.assertIn("QMessageBox.question(", self.review)
        self.assertIn("QMessageBox.StandardButton.No,", self.review)
        self.assertIn('expected_journal_fingerprint=fresh_item["journal_fingerprint"]', self.review)

    def test_retry_button_only_enables_for_verified_preflight(self):
        self.assertIn('retry_button.setEnabled(bool(gate["allowed"]))', self.review)
        self.assertIn("Automatic recovery is blocked:", self.review)


if __name__ == "__main__":
    unittest.main()
