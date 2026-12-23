"""P208.71 read-only profile-removal review dialog wiring regressions."""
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

    def test_review_dialog_is_explicitly_read_only(self):
        self.assertIn('setWindowTitle("Assistant removal review — read only")', self.window)
        self.assertIn("setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)", self.window)
        self.assertIn("does not retry removal, restore profiles, delete files, or resolve journals", self.window)

    def test_review_displays_registry_journal_archive_and_quarantine_state(self):
        for text in (
            "Journal state",
            "Journal IDs",
            "Archive evidence",
            "Quarantine",
            "Review status",
            "Profile ID:",
            "Quarantine path:",
            "Validation issue:",
        ):
            self.assertIn(text, self.window)

    def test_review_uses_inventory_service_and_does_not_call_recovery(self):
        self.assertIn("list_pending_profile_removals(", self.window)
        self.assertIn('archive_store=getattr(self, "_assistant_archive_store", None)', self.window)
        self.assertIn("Archive matches confirm decoded ", self.window)
        self.assertIn("schema and identity only, not cryptographic integrity.", self.window)
        start = self.window.index("    def _open_profile_removal_review")
        end = self.window.index("    def _remove_assistant_profile", start)
        method = self.window[start:end]
        self.assertNotIn("recover_pending_cleanup", method)
        self.assertNotIn("unlink(", method)
        self.assertNotIn("rmtree(", method)
        self.assertNotIn("os.replace(", method)

    def test_review_shows_platform_cleanup_capability_and_advisory_next_step(self):
        for text in (
            "Recommended next step",
            "cleanup_capability",
            "recommended_action_detail",
            "descriptor-safe cleanup capability",
            "Guidance:",
        ):
            self.assertIn(text, self.window)

    def test_empty_inventory_has_explicit_empty_state(self):
        self.assertIn("No pending assistant profile-removal journals were found.", self.window)


if __name__ == "__main__":
    unittest.main()
