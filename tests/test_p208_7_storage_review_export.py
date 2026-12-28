"""P208.7 Manage Storage archive inventory and explicit export UI checks."""
import unittest
from pathlib import Path


class StorageReviewExportUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.dialog = (cls.root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")

    def test_archive_entries_are_individually_selectable(self):
        self.assertIn("ConversationArchiveStore(archive_root)", self.dialog)
        self.assertIn("archive_store.list_archives()", self.dialog)
        self.assertIn("ARCHIVED CONVERSATION", self.dialog)
        self.assertIn('self._items[key] = ("archive", archived.session.profile_id, archived.session.session_id, archived.path)', self.dialog)

    def test_export_requires_user_selected_destination(self):
        self.assertIn("QFileDialog.getExistingDirectory", self.dialog)
        self.assertIn("EXPORT SELECTED FILES TO ANOTHER DRIVE", self.dialog)
        self.assertIn("StorageItemTransferService(roots)", self.dialog)

    def test_export_copies_and_never_moves_or_deletes_original(self):
        self.assertIn('transfer.transfer(source, destination, operation="copy")', self.dialog)
        self.assertIn("original managed items remain in place", self.dialog)

    def test_archive_rows_are_not_mistaken_for_deletable_live_sessions(self):
        self.assertIn('entry[0] in ("session", "backup", "legacy_backup")', self.dialog)
        self.assertIn('entry[0] in ("backup", "legacy_backup", "archive")', self.dialog)

    def test_storage_usage_includes_measured_folder_breakdown(self):
        # P208.52 moved the usage figures onto the unified, overlap-checked audit.
        # This test keeps its intent (a measured per-folder breakdown) against that
        # design instead of the superseded per-manager audit.
        self.assertIn("scan_storage_review_inventory(self._settings)", self.dialog)
        self.assertIn("format_storage_review_total(inventory)", self.dialog)
        self.assertIn("format_storage_review_roots(inventory)", self.dialog)

    def test_storage_usage_and_folder_breakdown_share_one_audit_scan(self):
        self.assertIn("inventory = scan_storage_review_inventory(self._settings)", self.dialog)
        self.assertEqual(self.dialog.count("scan_storage_review_inventory("), 1)
        self.assertNotIn("manager.usage_by_category()", self.dialog)
        self.assertNotIn("StorageQuotaManager(", self.dialog.split("def _refresh_usage")[1].split("def refresh(")[0])

    def test_user_can_refresh_all_configured_root_audits_and_inventory(self):
        self.assertIn('QPushButton("REFRESH STORAGE AUDIT")', self.dialog)
        self.assertIn("self._refresh_audit.clicked.connect(self.refresh)", self.dialog)
        self.assertIn("Measurements include configured active roots only", self.dialog)
        self.assertIn("def refresh(self)", self.dialog)
        self.assertIn("self._refresh_usage()", self.dialog)

    def test_export_action_refreshes_inventory_and_usage_without_moving_sources(self):
        export = self.dialog.index('QMessageBox.information(self, "Storage export result", summary)')
        refresh = self.dialog.index("self.refresh()", export)
        status = self.dialog.index("self._status_message(summary)", refresh)
        self.assertLess(export, refresh)
        self.assertLess(refresh, status)
        self.assertIn('operation="copy"', self.dialog)

    def test_delete_action_refreshes_audit_after_each_confirmed_cleanup(self):
        apply_delete = self.dialog.index("def _apply_delete(")
        refresh = self.dialog.index("self.refresh()", apply_delete)
        self.assertGreater(refresh, apply_delete)
        self.assertIn("self._status_message(message)", self.dialog[refresh:])

    def test_storage_review_exposes_explicit_refresh_and_measurement_timestamp(self):
        self.assertIn('QPushButton("REFRESH STORAGE MEASUREMENTS")', self.dialog)
        self.assertIn('self._refresh_usage_button.clicked.connect(self.refresh)', self.dialog)
        self.assertIn('datetime.now().astimezone()', self.dialog)
        self.assertIn("Measured at", self.dialog)

    def test_refresh_control_recovers_even_if_inventory_refresh_raises(self):
        refresh_start = self.dialog.index("def refresh(self) -> None:")
        refresh_end = self.dialog.index("def _refresh_contents(self)", refresh_start)
        refresh_body = self.dialog[refresh_start:refresh_end]
        self.assertIn("try:", refresh_body)
        self.assertIn("self._refresh_contents()", refresh_body)
        self.assertIn("finally:", refresh_body)
        self.assertIn('self._refresh_usage_button.setEnabled(True)', refresh_body)

    def test_failed_refresh_marks_previous_measurement_as_stale(self):
        refresh_start = self.dialog.index("def refresh(self) -> None:")
        refresh_end = self.dialog.index("def _refresh_contents(self)", refresh_start)
        refresh_body = self.dialog[refresh_start:refresh_end]
        self.assertIn("except (OSError, ValueError, RuntimeError) as exc:", refresh_body)
        self.assertIn("last completed measurement", refresh_body)
        self.assertIn("must not be treated as current", refresh_body)
        self.assertIn('"Storage refresh incomplete"', refresh_body)

    def test_storage_review_distinguishes_active_roots_from_retained_migration_sources(self):
        self.assertIn("currently configured active roots are counted", self.dialog)
        self.assertIn("retained old migration sources outside these roots are not included", self.dialog)
        self.assertIn("self._settings.conversation_root", self.dialog)
        self.assertIn("self._settings.archive_root", self.dialog)
        self.assertIn("self._settings.backup_root", self.dialog)

    def test_export_is_disabled_for_active_conversation_selection(self):
        self.assertIn('entry[0] not in ("backup", "legacy_backup", "archive")', self.dialog)
        self.assertIn('self._export_selected.setEnabled(transferable)', self.dialog)


if __name__ == "__main__":
    unittest.main()
