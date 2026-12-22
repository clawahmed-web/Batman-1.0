"""P208.34: task storage is visible in the read-only Storage Review summary."""
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.task_storage_roots import format_task_storage_inventory


class TaskStorageReviewInventoryTests(unittest.TestCase):
    def test_formats_measured_and_not_created_roots_without_inventing_quotas(self):
        inventory = SimpleNamespace(
            complete=True,
            roots=(
                SimpleNamespace(
                    label="Background task workspace", status="measured",
                    measured_bytes=2 * 1024 * 1024, category_bytes=(("task-a", 2 * 1024 * 1024),),
                    entry_count=3,
                ),
                SimpleNamespace(
                    label="Background task reports", status="not_created",
                    measured_bytes=0, category_bytes=(), entry_count=0,
                ),
            ),
        )
        rows = format_task_storage_inventory(inventory)
        self.assertIn("Background task workspace: 2.00 MB", rows[0])
        self.assertIn("By folder: task-a 2.0 MB", rows[0])
        self.assertIn("usage-only", rows[0])
        self.assertEqual(rows[1], "Background task reports: not created · usage-only")
        self.assertNotIn("GB left", " ".join(rows))

    def test_unavailable_roots_are_not_rendered_as_zero(self):
        inventory = SimpleNamespace(
            complete=False,
            roots=(SimpleNamespace(
                label="Task history metadata", status="unavailable",
                measured_bytes=None, category_bytes=(), entry_count=None,
            ),),
        )
        rows = format_task_storage_inventory(inventory)
        self.assertIn("usage unavailable", rows[0])
        self.assertIn("inventory incomplete", rows[1])
        self.assertNotIn("0.00 MB", " ".join(rows))

    def test_storage_review_refresh_calls_the_read_only_task_inventory(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "storage_review_dialog.py"
        ).read_text(encoding="utf-8")
        self.assertIn("build_desktop_task_storage_roots()", source)
        self.assertIn("UnifiedStorageInventoryService(", source)
        self.assertIn("format_task_storage_inventory(task_inventory)", source)
        self.assertIn("usage-only categories", source)


if __name__ == "__main__":
    unittest.main()
