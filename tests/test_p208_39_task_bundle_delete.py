"""P208.39: explicit reversible task-bundle deletion tests."""
import json
import tempfile
import unittest
from pathlib import Path

from core.task_bundle_delete import TaskBundleDeleteService


class TaskBundleDeleteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.tasks = self.base / "memory" / "tasks"
        self.reports = self.base / "reports"
        self.tasks.mkdir(parents=True)
        self.reports.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def make_task(self, task_id="t001", status="done", report_name=None):
        workdir = self.tasks / task_id
        workdir.mkdir()
        (workdir / "notes.md").write_text("working notes", encoding="utf-8")
        (self.tasks / f"{task_id}.turns.json").write_text("[]", encoding="utf-8")
        report = self.reports / (report_name or f"{task_id}.md")
        report.write_text("final report", encoding="utf-8")
        (self.tasks / f"{task_id}.json").write_text(json.dumps({
            "id": task_id, "title": f"Task {task_id}", "agent": "JARVIS",
            "status": status, "created": 1, "finished": 2 if status == "done" else 0,
            "report": str(report),
        }), encoding="utf-8")
        return report

    def service(self):
        return TaskBundleDeleteService(self.tasks, self.reports)

    def test_requires_explicit_confirmation(self):
        self.make_task()
        with self.assertRaises(PermissionError):
            self.service().delete("t001")
        self.assertTrue((self.tasks / "t001.json").exists())

    def test_moves_task_bundle_to_deleted_items_and_restores_it(self):
        report = self.make_task()
        service = self.service()
        deleted_path = service.delete("t001", confirmed=True)
        self.assertFalse((self.tasks / "t001.json").exists())
        self.assertFalse((self.tasks / "t001.turns.json").exists())
        self.assertFalse((self.tasks / "t001" / "notes.md").exists())
        self.assertFalse(report.exists())
        self.assertTrue((deleted_path / "manifest.json").is_file())
        deleted = service.list_deleted()
        self.assertEqual(len(deleted), 1)
        self.assertEqual(deleted[0]["task_id"], "t001")

        service.restore("t001", confirmed=True)
        self.assertTrue((self.tasks / "t001.json").is_file())
        self.assertTrue((self.tasks / "t001.turns.json").is_file())
        self.assertEqual((self.tasks / "t001" / "notes.md").read_text(encoding="utf-8"), "working notes")
        self.assertEqual(report.read_text(encoding="utf-8"), "final report")
        self.assertEqual(service.list_deleted(), ())

    def test_refuses_active_and_unknown_status_tasks(self):
        self.make_task("running-task", status="running")
        with self.assertRaisesRegex(ValueError, "terminal"):
            self.service().delete("running-task", confirmed=True)
        self.make_task("unknown-task", status="unknown")
        with self.assertRaisesRegex(ValueError, "terminal"):
            self.service().delete("unknown-task", confirmed=True)

    def test_refuses_shared_report_to_protect_other_task(self):
        report = self.make_task("t001", report_name="shared.md")
        self.make_task("t002", report_name="shared.md")
        with self.assertRaisesRegex(ValueError, "shared with another task"):
            self.service().delete("t001", confirmed=True)
        self.assertTrue((self.tasks / "t001.json").exists())
        self.assertTrue(report.exists())

    def test_restore_never_overwrites_existing_files(self):
        self.make_task()
        service = self.service()
        service.delete("t001", confirmed=True)
        original = self.tasks / "t001.json"
        original.write_text("keep this file", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            service.restore("t001", confirmed=True)
        self.assertEqual(original.read_text(encoding="utf-8"), "keep this file")
        self.assertTrue(service.list_deleted())

    def test_rejects_symlinked_artifacts(self):
        self.make_task()
        outside = self.base / "outside.txt"
        outside.write_text("outside", encoding="utf-8")
        link = self.tasks / "t001" / "link.txt"
        link.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "issues"):
            self.service().delete("t001", confirmed=True)
        self.assertTrue(outside.exists())
        self.assertTrue((self.tasks / "t001.json").exists())


if __name__ == "__main__":
    unittest.main()
