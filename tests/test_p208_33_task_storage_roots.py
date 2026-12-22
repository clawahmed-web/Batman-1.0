"""P208.33: register task workspace, reports and metadata DB separately."""
import tempfile
import unittest
from pathlib import Path

from core.task_storage_roots import (
    build_desktop_task_storage_roots,
    extend_inventory_roots,
)
from core.unified_storage_inventory import (
    StorageRootSpec,
    UnifiedStorageInventoryService,
)


class DesktopTaskStorageRootTests(unittest.TestCase):
    def test_builds_three_independent_usage_only_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            tasks = base / "memory" / "tasks"
            reports = base / "reports"
            database = base / "memory" / "task_history.sqlite3"

            roots = build_desktop_task_storage_roots(
                tasks_root=tasks, reports_root=reports,
                history_database=database,
            )

            self.assertEqual(
                [root.root_id for root in roots],
                ["task-workspace", "task-reports", "task-history-database"],
            )
            self.assertEqual([root.kind for root in roots],
                             ["directory", "directory", "file"])
            self.assertTrue(all(root.quota_bytes is None for root in roots))
            inventory = UnifiedStorageInventoryService(roots).scan()
            self.assertTrue(inventory.complete)
            self.assertEqual(
                [root.status for root in inventory.roots],
                ["not_created", "not_created", "not_created"],
            )

    def test_counts_workspace_reports_and_database_without_parent_overlap(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            tasks = base / "memory" / "tasks"
            reports = base / "reports"
            database = base / "memory" / "task_history.sqlite3"
            (tasks / "task-1").mkdir(parents=True)
            reports.mkdir()
            (tasks / "task-1" / "checkpoint.json").write_bytes(b"checkpoint")
            (reports / "report.md").write_bytes(b"report")
            database.parent.mkdir(parents=True, exist_ok=True)
            database.write_bytes(b"sqlite-metadata")

            inventory = UnifiedStorageInventoryService(
                build_desktop_task_storage_roots(
                    tasks_root=tasks, reports_root=reports,
                    history_database=database,
                )
            ).scan()

            self.assertTrue(inventory.complete)
            self.assertEqual(
                inventory.total_measured_bytes,
                len(b"checkpoint") + len(b"report") + len(b"sqlite-metadata"),
            )
            self.assertEqual(
                [root.measured_bytes for root in inventory.roots],
                [len(b"checkpoint"), len(b"report"), len(b"sqlite-metadata")],
            )

    def test_extension_preserves_existing_roots_and_rejects_overlap(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            existing = StorageRootSpec("conversations", "Conversations",
                                       base / "conversations")
            task_roots = build_desktop_task_storage_roots(
                tasks_root=base / "memory" / "tasks",
                reports_root=base / "reports",
                history_database=base / "memory" / "task_history.sqlite3",
            )
            combined = extend_inventory_roots([existing], task_roots)
            self.assertEqual(combined[0], existing)
            self.assertEqual(len(combined), 4)
            UnifiedStorageInventoryService(combined)

            overlapping = StorageRootSpec(
                "memory-parent", "Memory parent", base / "memory"
            )
            with self.assertRaises(ValueError):
                UnifiedStorageInventoryService(
                    [overlapping, task_roots[0], task_roots[2]]
                )

    def test_default_paths_match_production_desktop_helpers(self):
        from core.paths import data
        from core.tasks.desktop import reports_dir, tasks_dir

        roots = build_desktop_task_storage_roots()
        self.assertEqual(roots[0].path, Path(tasks_dir()).absolute())
        self.assertEqual(roots[1].path, Path(reports_dir()).absolute())
        self.assertEqual(
            roots[2].path, Path(data("memory", "task_history.sqlite3")).absolute()
        )


if __name__ == "__main__":
    unittest.main()
