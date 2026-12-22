"""P208.9 explicit archive-only deletion UI regression checks."""
import unittest
from pathlib import Path


class StorageArchiveDeleteUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.dialog = (cls.root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")

    def test_archive_delete_has_a_dedicated_control(self):
        self.assertIn('QPushButton("DELETE SELECTED ARCHIVED COPIES")', self.dialog)
        self.assertIn("self._delete_archives.clicked.connect(self._delete_selected_archives)", self.dialog)

    def test_archive_delete_is_enabled_only_for_archive_selection(self):
        self.assertIn('all(entry[0] == "archive" for entry in selected)', self.dialog)
        self.assertIn("self._delete_archives.setEnabled(", self.dialog)

    def test_archive_delete_requires_confirmation(self):
        self.assertIn('self._confirm(selected, "permanently delete archived copies")', self.dialog)
        self.assertIn("QMessageBox.StandardButton.No", self.dialog)

    def test_archive_delete_uses_explicit_confirmation_contract(self):
        self.assertIn("archive_store.delete(", self.dialog)
        self.assertIn("confirmed=True", self.dialog)

    def test_archive_delete_validates_expected_profile_and_session_path(self):
        self.assertIn("archive_store._path(profile_id, session_id)", self.dialog)
        self.assertIn("Selected archive is outside its expected profile/session path", self.dialog)

    def test_archive_delete_respects_configured_archive_quota_root(self):
        self.assertIn("self._settings.archive_quota_bytes", self.dialog)
        self.assertIn("StorageQuotaManager(", self.dialog)

    def test_archive_delete_does_not_route_archives_through_live_session_delete(self):
        self.assertIn('if kind == "archive":', self.dialog)
        self.assertIn('entry[0] in ("session", "backup", "legacy_backup")', self.dialog)
        self.assertIn('entry[0] == "archive"', self.dialog)

    def test_confirmation_warns_that_archive_deletion_is_permanent(self):
        self.assertIn("Archived copies selected for permanent deletion", self.dialog)
        self.assertIn("Export them first", self.dialog)


if __name__ == "__main__":
    unittest.main()
