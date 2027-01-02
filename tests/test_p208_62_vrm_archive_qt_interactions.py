"""P208.62 exercises retained VRM archive review through real offscreen Qt widgets."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
import unittest
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QMessageBox

from gui import profile_asset_review_dialog as ui


class RetainedArchiveQtInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.inventory = patch.object(
            ui, "scan_profile_asset_inventory",
            return_value=SimpleNamespace(status="not_created", measured_bytes=None, entries=[]),
        )
        self.inventory.start()
        self.addCleanup(self.inventory.stop)
        self.dialog = ui.ProfileAssetReviewDialog(config_root=".")
        self.addCleanup(self.dialog.close)
        self.addCleanup(self.dialog.deleteLater)
        self.dialog._avatar_store_and_profiles = lambda: ({"assistant-a": object()}, object())
        self.backup = {
            "profile_id": "assistant-a",
            "profile_active": True,
            "backup_id": "backup-001",
            "size_bytes": 128,
            "sha256": "a" * 64,
        }

    def _select(self, action):
        return [
            ("assistant-a · ACTIVE ASSISTANT · backup-001 · 128 bytes · aaaaaaaaaaaa", True),
            (action, True),
        ]

    def test_cancel_at_backup_selection_performs_no_archive_action(self):
        with patch.object(ui, "list_retained_avatar_backups", return_value=[self.backup]), \
             patch.object(ui.QInputDialog, "getItem", return_value=("", False)), \
             patch.object(ui, "export_retained_avatar_backup") as export, \
             patch.object(ui, "restore_retained_avatar_backup") as restore:
            self.dialog._review_retained_avatar_backups()
        export.assert_not_called()
        restore.assert_not_called()

    def test_removed_assistant_can_export_but_cancelled_file_picker_stops(self):
        removed = dict(self.backup, profile_active=False)
        with patch.object(ui, "list_retained_avatar_backups", return_value=[removed]), \
             patch.object(ui.QInputDialog, "getItem",
                          side_effect=[("assistant-a · REMOVED ASSISTANT · backup-001 · 128 bytes · aaaaaaaaaaaa", True),
                                       ("EXPORT BACKUP PACKAGE", True)]), \
             patch.object(ui.QFileDialog, "getSaveFileName", return_value=("", "")), \
             patch.object(ui.QMessageBox, "warning") as confirm, \
             patch.object(ui, "export_retained_avatar_backup") as export:
            self.dialog._review_retained_avatar_backups()
        confirm.assert_not_called()
        export.assert_not_called()

    def test_restore_confirmation_defaults_to_no_and_no_cancels_restore(self):
        with patch.object(ui, "list_retained_avatar_backups", return_value=[self.backup]), \
             patch.object(ui.QInputDialog, "getItem",
                          side_effect=self._select("RESTORE TO ORIGINAL ASSISTANT")), \
             patch.object(ui.QMessageBox, "warning", return_value=QMessageBox.StandardButton.No) as confirm, \
             patch.object(ui, "restore_retained_avatar_backup") as restore:
            self.dialog._review_retained_avatar_backups()
        self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
        restore.assert_not_called()

    def test_export_failure_is_reported_without_restoring_or_deleting_source(self):
        with patch.object(ui, "list_retained_avatar_backups", return_value=[self.backup]), \
             patch.object(ui.QInputDialog, "getItem", side_effect=self._select("EXPORT BACKUP PACKAGE")), \
             patch.object(ui.QFileDialog, "getSaveFileName", return_value=("/tmp/archive.zip", "")), \
             patch.object(ui.QMessageBox, "warning", side_effect=[
                 QMessageBox.StandardButton.Yes, None
             ]) as warning, \
             patch.object(ui, "export_retained_avatar_backup", side_effect=OSError("disk full")), \
             patch.object(ui, "restore_retained_avatar_backup") as restore:
            self.dialog._review_retained_avatar_backups()
        self.assertEqual(warning.call_count, 2)
        self.assertEqual(warning.call_args.args[1], "Retained backup export failed")
        restore.assert_not_called()


if __name__ == "__main__":
    unittest.main()
