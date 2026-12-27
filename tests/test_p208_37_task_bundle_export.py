"""P208.37: verified task bundle export tests."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from core.task_bundle_export import TaskBundleExportService


class TaskBundleExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.tasks = self.base / "memory" / "tasks"
        self.reports = self.base / "reports"
        self.destination = self.base / "external-drive"
        self.tasks.mkdir(parents=True)
        self.reports.mkdir()
        self.destination.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def make_task(self, task_id="t001", status="done"):
        workdir = self.tasks / task_id
        workdir.mkdir()
        (workdir / "notes.md").write_text("working notes", encoding="utf-8")
        (self.tasks / f"{task_id}.turns.json").write_text("[]", encoding="utf-8")
        report = self.reports / f"{task_id}.md"
        report.write_text("final report", encoding="utf-8")
        (self.tasks / f"{task_id}.json").write_text(json.dumps({
            "id": task_id, "title": "Reviewed task", "agent": "JARVIS",
            "status": status, "created": 1, "finished": 2,
            "report": str(report),
        }), encoding="utf-8")

    def test_exports_all_artifacts_and_writes_hash_manifest(self):
        self.make_task()
        result = TaskBundleExportService(self.tasks, self.reports).export(
            "t001", self.destination
        )
        self.assertTrue((result / "task-workspace" / "t001.json").is_file())
        self.assertTrue((result / "task-workspace" / "t001.turns.json").is_file())
        self.assertTrue((result / "task-workspace" / "t001" / "notes.md").is_file())
        self.assertTrue((result / "task-reports" / "t001.md").is_file())
        manifest = json.loads((result / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["format"], "batman-task-bundle-export-v1")
        self.assertEqual(len(manifest["files"]), 4)
        for entry in manifest["files"]:
            path = result / entry["path"]
            self.assertEqual(path.stat().st_size, entry["size_bytes"])
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"]
            )

    def test_refuses_active_task_export(self):
        self.make_task(status="running")
        with self.assertRaisesRegex(ValueError, "active tasks"):
            TaskBundleExportService(self.tasks, self.reports).export(
                "t001", self.destination
            )
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_refuses_overwrite_and_preserves_existing_destination(self):
        self.make_task()
        existing = self.destination / "task-t001"
        existing.mkdir()
        marker = existing / "keep.txt"
        marker.write_text("do not overwrite", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            TaskBundleExportService(self.tasks, self.reports).export(
                "t001", self.destination
            )
        self.assertEqual(marker.read_text(encoding="utf-8"), "do not overwrite")

    def test_refuses_missing_or_corrupt_bundle(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            TaskBundleExportService(self.tasks, self.reports).export(
                "missing", self.destination
            )
        self.make_task()
        (self.tasks / "t001" / "unsafe-link").write_text("placeholder", encoding="utf-8")
        # A malformed task record cannot be silently exported.
        (self.tasks / "t001.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not found"):
            TaskBundleExportService(self.tasks, self.reports).export(
                "t001", self.destination
            )

    def test_failed_copy_leaves_no_partial_export_directory(self):
        self.make_task()
        report = self.reports / "t001.md"
        report.unlink()
        with self.assertRaisesRegex(ValueError, "issues"):
            TaskBundleExportService(self.tasks, self.reports).export(
                "t001", self.destination
            )
        self.assertEqual(list(self.destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
