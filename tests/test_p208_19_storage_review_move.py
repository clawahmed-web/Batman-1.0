"""P208.19 Manage Storage verified move action UI regressions."""
import unittest
from pathlib import Path


class StorageReviewMoveUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.dialog = (root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")

    def test_move_control_is_visible_and_accessibly_described(self):
        self.assertIn("MOVE SELECTED ARCHIVES/BACKUPS TO ANOTHER DRIVE", self.dialog)
        self.assertIn("self._move_selected.clicked.connect(self._move_selected_files)", self.dialog)
        self.assertIn("The destination is verified before the original is removed", self.dialog)

    def test_move_is_enabled_only_for_archive_and_recovery_backup_selections(self):
        self.assertIn('entry[0] in ("backup", "legacy_backup", "archive")', self.dialog)
        self.assertIn("self._move_selected.setEnabled(transferable)", self.dialog)
        self.assertIn('entry[0] not in allowed_kinds', self.dialog)

    def test_move_requires_explicit_confirmation_defaulting_to_no(self):
        method = self.dialog[self.dialog.index("def _move_selected_files"):]
        self.assertIn("Confirm verified storage move", method)
        self.assertIn("QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No", method)
        self.assertIn("QMessageBox.StandardButton.No", method)

    def test_move_requires_a_different_filesystem_from_each_selected_source(self):
        method = self.dialog[self.dialog.index("def _move_selected_files"):]
        self.assertIn("source.stat().st_dev == target_root.stat().st_dev", method)
        self.assertIn("Choose a destination on a different drive", method)

    def test_move_rejects_destinations_overlapping_active_storage_roots(self):
        method = self.dialog[self.dialog.index("def _move_selected_files"):]
        self.assertIn("Choose a destination folder outside all active BATMAN storage roots", method)
        self.assertIn("managed_root in target_root.parents", method)
        self.assertIn("target_root in managed_root.parents", method)

    def test_move_uses_verified_move_service_and_reports_retained_sources(self):
        method = self.dialog[self.dialog.index("def _move_selected_files"):]
        self.assertIn('transfer.transfer(source, destination, operation="move")', method)
        self.assertIn("result.source_retained", method)
        self.assertIn("Both copies retained for review", method)
        self.assertIn("self.refresh()", method)
        self.assertIn("self._status_message(summary)", method)

    def test_active_conversations_are_not_eligible_for_move(self):
        method = self.dialog[self.dialog.index("def _move_selected_files"):]
        self.assertIn('allowed_kinds = ("backup", "legacy_backup", "archive")', method)
        self.assertIn("Active conversations cannot be moved with this action", method)


if __name__ == "__main__":
    unittest.main()
