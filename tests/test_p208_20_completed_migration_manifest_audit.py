"""P208.20 completed-migration audit UI contract regressions."""
import unittest
from pathlib import Path


class CompletedMigrationAuditUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.dialog = (root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")

    def test_completed_migration_review_is_available_and_read_only(self):
        self.assertIn('QPushButton("Review completed storage migrations…")', self.dialog)
        self.assertIn("self._review_completed_migrations", self.dialog)
        self.assertIn("list_completed_migrations()", self.dialog)
        self.assertIn("This report never deletes or changes either folder", self.dialog)
        self.assertIn("Both folders are left untouched", self.dialog)

    def test_review_reports_manifest_match_and_active_destination_state(self):
        self.assertIn("ACTIVE DESTINATION VERIFIED", self.dialog)
        self.assertIn("SOURCE CHANGED/UNAVAILABLE", self.dialog)
        self.assertIn("destination_active", self.dialog)
        self.assertIn("destination_verified", self.dialog)
        self.assertIn("source_verified", self.dialog)

    def test_successful_migration_reports_manifest_or_preservation_warning(self):
        self.assertIn('QMessageBox.information(self, "Storage migration completed", message)', self.dialog)
        self.assertIn("Audit manifest:", self.dialog)
        self.assertIn("Keep both folders", self.dialog)


if __name__ == "__main__":
    unittest.main()
