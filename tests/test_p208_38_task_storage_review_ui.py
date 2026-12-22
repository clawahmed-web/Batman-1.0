"""P208.38: ensure Manage Storage exposes task review and verified export."""
import unittest
from pathlib import Path


class TaskStorageReviewUiWiringTests(unittest.TestCase):
    def test_manage_storage_opens_task_review_dialog(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "storage_review_dialog.py"
        ).read_text(encoding="utf-8")
        self.assertIn('QPushButton("REVIEW BACKGROUND TASKS")', source)
        self.assertIn("self._review_task_storage.clicked.connect(self._open_task_storage_review)", source)
        self.assertIn("TaskStorageReviewDialog(parent=self)", source)

    def test_task_review_lists_bundle_metadata_and_protects_unsafe_rows(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "task_storage_review_dialog.py"
        ).read_text(encoding="utf-8")
        for expected in (
            "bundle.title", "bundle.assistant", "bundle.status",
            "bundle.file_count", "bundle.measured_bytes",
            "bundle.active or bundle.review_required",
            "Qt.ItemFlag.ItemIsUserCheckable",
        ):
            self.assertIn(expected, source)

    def test_export_requires_selected_terminal_bundle_and_uses_verified_service(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "task_storage_review_dialog.py"
        ).read_text(encoding="utf-8")
        self.assertIn("TaskBundleExportService", source)
        self.assertIn("self._export.export(task_id, destination)", source)
        self.assertIn("QFileDialog.getExistingDirectory", source)
        self.assertIn("Active tasks and bundles", (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "task_storage_review_dialog.py"
        ).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
