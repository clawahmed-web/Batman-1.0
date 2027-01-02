"""P208.81 real offscreen Qt interaction coverage for profile-removal recovery review."""
import ast
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLabel, QMainWindow, QMessageBox, QPushButton, QTableWidget, QVBoxLayout

class _ReviewTimer:
    """Suppress only the post-success asynchronous dialog reopen in this harness."""
    @staticmethod
    def singleShot(*_args):
        return None


ROOT = Path(__file__).resolve().parents[1]


def _load_review_method():
    """Compile the production MainWindow method without importing the full desktop runtime."""
    source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
    module = ast.parse(source, filename="app/gui/window.py")
    main_window = next(
        node for node in module.body
        if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
    )
    method = next(
        node for node in main_window.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_open_profile_removal_review"
    )
    namespace = {
        "QMessageBox": QMessageBox,
        "QLabel": QLabel,
        "QPushButton": QPushButton,
        "QTableWidget": QTableWidget,
        "QTimer": _ReviewTimer,
        "Qt": Qt,
        "QVBoxLayout": QVBoxLayout,
    }
    exec(compile(ast.Module(body=[method], type_ignores=[]), "app/gui/window.py", "exec"), namespace)
    return namespace[method.name]


def _eligible_item(**changes):
    item = {
        "profile_id": "custom_one",
        "display_name": "Custom One",
        "journal_path": "/temporary/config/.profile-removal-custom_one.json",
        "journal_fingerprint": "a" * 64,
        "journal_state": "registry_removed_cleanup_pending",
        "journal_review_status": "committed_cleanup_review",
        "quarantine_path": "/temporary/avatars/.profile-removal-custom_one.pending",
        "quarantine_status": "present_directory",
        "archive_evidence_status": "verified",
        "archive_verified_count": 2,
        "archive_missing_count": 0,
        "archive_ambiguous_count": 0,
        "archive_evidence_problem": "",
        "archived_conversation_count": 2,
        "registry_present": False,
        "problem": "",
        "review_status": "committed_cleanup_review",
        "cleanup_capability": "descriptor_safe_recursive_cleanup_available",
        "recommended_action": "retry_recovery_on_this_platform",
        "recommended_action_detail": "Guarded retry is eligible.",
    }
    item.update(changes)
    return item


class ProfileRemovalReviewQtHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])
        cls.review_method = _load_review_method()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.host = QMainWindow()
        self.addCleanup(self.host.close)
        self.addCleanup(self.host.deleteLater)
        self.host._assistant_session_registry = object()
        self.host._assistant_session_store = object()
        self.host._assistant_archive_store = object()
        self.host._get_assistant_archive_store = MagicMock(return_value=self.host._assistant_archive_store)
        # Bind from the class attribute: reading it off the instance would already
        # bind it to this TestCase, and a bound method returns itself from __get__.
        self.host._open_profile_removal_review = type(self).review_method.__get__(self.host, QMainWindow)
        self.profiles = {"custom_one": object()}
        self.avatar_store = MagicMock()
        self.avatar_store.root = self.root / "avatars"
        self.item = _eligible_item(
            journal_path=str(self.root / "config" / ".profile-removal-custom_one.json"),
            quarantine_path=str(self.root / "avatars" / ".profile-removal-custom_one.pending"),
        )
        self.inventory = {"scan_problem": "", "items": [self.item]}

    def _patch_review_dependencies(self, inventory=None):
        selected_inventory = inventory if inventory is not None else self.inventory
        stack = [
            patch("core.assistant_profiles.initialize_profiles", return_value=self.profiles),
            patch("core.paths.config_dir", return_value=self.root / "config"),
            patch("core.avatar_model_store.AvatarModelStore", return_value=self.avatar_store),
            patch("core.profile_removal_status.list_pending_profile_removals", return_value=selected_inventory),
        ]
        for manager in stack:
            manager.start()
            self.addCleanup(manager.stop)

    def _run_dialog(self, interaction):
        failures = []
        dialog_ref = []

        def dispatch():
            dialog = QApplication.activeModalWidget()
            try:
                if dialog is None:
                    raise AssertionError("The real recovery review dialog did not become modal.")
                dialog_ref.append(dialog)
                interaction(dialog)
            except Exception as exc:
                failures.append(exc)
                if dialog is not None:
                    dialog.reject()

        QTimer.singleShot(0, dispatch)
        QTimer.singleShot(
            5000,
            lambda: (
                dialog_ref[0].reject()
                if dialog_ref and dialog_ref[0].isVisible() else None
            ),
        )
        self.host._open_profile_removal_review()
        self.assertFalse(failures, str(failures))

    def _select_first_row(self, dialog):
        table = dialog.findChild(QTableWidget, "pendingProfileRemovalJournalTable")
        self.assertIsNotNone(table)
        table.setCurrentCell(0, 0)
        return table

    def test_keyboard_selection_updates_real_retry_status_and_missing_stores_stay_disabled(self):
        self.host._assistant_session_registry = None
        self._patch_review_dependencies()
        def interact(dialog):
            table = dialog.findChild(QTableWidget, "pendingProfileRemovalJournalTable")
            self.assertIsNotNone(table)
            table.setFocus()
            QTest.keyClick(table, Qt.Key.Key_Down)
            self.assertEqual(table.currentRow(), 0)
            retry = dialog.findChild(QPushButton, "profileRemovalRetryButton")
            status = dialog.findChild(QLabel, "profileRemovalRetryStatus")
            self.assertFalse(retry.isEnabled())
            self.assertIn("Open Conversations first", status.text())
            dialog.reject()
        self._run_dialog(interact)
        self.host._get_assistant_archive_store.assert_not_called()

    def test_no_default_confirmation_cancels_without_calling_lifecycle(self):
        self._patch_review_dependencies()
        with patch("core.profile_lifecycle.AssistantProfileLifecycle") as lifecycle, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as confirm:
            def interact(dialog):
                self._select_first_row(dialog)
                retry = dialog.findChild(QPushButton, "profileRemovalRetryButton")
                self.assertTrue(retry.isEnabled())
                retry.click()
                self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
                lifecycle.assert_not_called()
                dialog.reject()
            self._run_dialog(interact)

    def test_explicit_yes_rechecks_inventory_and_calls_guarded_lifecycle_with_fingerprint(self):
        self._patch_review_dependencies()
        lifecycle_instance = MagicMock()
        lifecycle_instance.recover_pending_cleanup.return_value = True
        with patch("core.profile_lifecycle.AssistantProfileLifecycle", return_value=lifecycle_instance) as lifecycle, \
             patch("core.profile_removal_status.list_pending_profile_removals", side_effect=[self.inventory, self.inventory]) as scan, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), \
             patch.object(QMessageBox, "information"), \
             patch.object(QMessageBox, "warning"):
            def interact(dialog):
                self._select_first_row(dialog)
                retry = dialog.findChild(QPushButton, "profileRemovalRetryButton")
                self.assertTrue(retry.isEnabled())
                retry.click()
                self.assertFalse(dialog.isVisible())
            self._run_dialog(interact)
        self.assertEqual(scan.call_count, 2)
        lifecycle.assert_called_once()
        lifecycle_instance.recover_pending_cleanup.assert_called_once_with(
            "custom_one", expected_journal_fingerprint="a" * 64
        )

    def test_changed_journal_fingerprint_blocks_retry_and_preserves_review_row(self):
        self._patch_review_dependencies()
        fresh = dict(self.item, journal_fingerprint="b" * 64)
        with patch("core.profile_removal_status.list_pending_profile_removals",
                   side_effect=[self.inventory, {"scan_problem": "", "items": [fresh]}]), \
             patch("core.profile_lifecycle.AssistantProfileLifecycle") as lifecycle, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), \
             patch.object(QMessageBox, "warning") as warning:
            def interact(dialog):
                self._select_first_row(dialog)
                retry = dialog.findChild(QPushButton, "profileRemovalRetryButton")
                self.assertTrue(retry.isEnabled())
                retry.click()
                self.assertFalse(retry.isEnabled())
                self.assertIn("review changed", warning.call_args.args[2])
                self.assertEqual(self.item["journal_fingerprint"], "a" * 64)
                lifecycle.assert_not_called()
                dialog.reject()
            self._run_dialog(interact)

    def test_empty_inventory_has_real_empty_state_and_temporary_config_root(self):
        empty = {"scan_problem": "", "items": []}
        self._patch_review_dependencies(empty)
        with patch("core.profile_lifecycle.AssistantProfileLifecycle"):
            def interact(dialog):
                label = dialog.findChild(QLabel, "profileRemovalReviewEmptyState")
                self.assertIsNotNone(label)
                self.assertIn("No pending assistant profile-removal journals", label.text())
                dialog.reject()
            self._run_dialog(interact)
        self.assertEqual(self.avatar_store.root, self.root / "avatars")


if __name__ == "__main__":
    unittest.main()
