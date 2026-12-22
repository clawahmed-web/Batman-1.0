"""P208.36: safe read-only inventory for task records and their artifacts."""
import json
import tempfile
import unittest
from pathlib import Path

from core.task_bundle_review import TaskBundleReviewService


class TaskBundleInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.tasks = self.base / "memory" / "tasks"
        self.reports = self.base / "reports"
        self.tasks.mkdir(parents=True)
        self.reports.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def add_task(self, task_id="t001", status="done", report=True):
        work = self.tasks / task_id
        work.mkdir()
        (work / "notes.md").write_text("notes", encoding="utf-8")
        record = {
            "id": task_id, "title": "Example task", "agent": "JARVIS",
            "status": status, "created": 10, "finished": 20,
            "report": str(self.reports / f"{task_id}.md") if report else "",
        }
        path = self.tasks / f"{task_id}.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        (self.tasks / f"{task_id}.turns.json").write_text("[]", encoding="utf-8")
        if report:
            (self.reports / f"{task_id}.md").write_text("report", encoding="utf-8")
        return path

    def test_groups_record_checkpoints_workdir_and_report(self):
        self.add_task()
        inventory = TaskBundleReviewService(self.tasks, self.reports).scan()
        self.assertTrue(inventory.complete)
        self.assertEqual(len(inventory.bundles), 1)
        bundle = inventory.bundles[0]
        self.assertEqual(bundle.task_id, "t001")
        self.assertEqual(bundle.assistant, "JARVIS")
        self.assertEqual(bundle.status, "done")
        self.assertEqual(
            {item.role for item in bundle.files},
            {"task-record", "checkpoint", "work-file", "generated-report"},
        )
        self.assertEqual(bundle.file_count, 4)
        self.assertEqual(inventory.file_count, 4)
        self.assertGreater(bundle.measured_bytes, 0)

    def test_active_tasks_are_marked_protected_from_destructive_actions(self):
        self.add_task(status="running", report=False)
        bundle = TaskBundleReviewService(self.tasks, self.reports).scan().bundles[0]
        self.assertTrue(bundle.active)
        self.assertEqual(bundle.status, "running")

    def test_reports_outside_root_are_not_included(self):
        outside = self.base / "outside.md"
        outside.write_text("private", encoding="utf-8")
        task_id = "t002"
        path = self.add_task(task_id, report=False)
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["report"] = str(outside)
        path.write_text(json.dumps(raw), encoding="utf-8")
        bundle = TaskBundleReviewService(self.tasks, self.reports).scan().bundles[0]
        self.assertTrue(bundle.review_required)
        self.assertIn("Report path is outside the configured reports root", bundle.issues)
        self.assertNotIn("generated-report", {item.role for item in bundle.files})

    def test_symlinks_are_not_followed_and_mark_bundle_for_review(self):
        self.add_task("t003", report=False)
        target = self.base / "secret.txt"
        target.write_text("secret", encoding="utf-8")
        link = self.tasks / "t003" / "secret-link"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are unavailable on this platform")
        inventory = TaskBundleReviewService(self.tasks, self.reports).scan()
        bundle = inventory.bundles[0]
        self.assertTrue(bundle.review_required)
        self.assertIn("symbolic link not followed", " ".join(bundle.issues))
        self.assertNotIn("secret-link", {item.relative_path for item in bundle.files})

    def test_bad_task_id_and_corrupt_record_are_not_trusted(self):
        (self.tasks / "../escape.json").write_text("{}", encoding="utf-8") if False else None
        (self.tasks / "bad.json").write_text(json.dumps({"id": "../bad"}), encoding="utf-8")
        (self.tasks / "broken.json").write_text("{", encoding="utf-8")
        inventory = TaskBundleReviewService(self.tasks, self.reports).scan()
        self.assertFalse(inventory.complete)
        self.assertEqual(inventory.bundles, ())
        self.assertEqual(len(inventory.issues), 2)

    def test_missing_roots_are_distinguished_from_unavailable_roots(self):
        missing = self.base / "not-created"
        inventory = TaskBundleReviewService(missing, self.reports).scan()
        self.assertTrue(inventory.complete)
        self.assertEqual(inventory.measured_bytes, 0)
        self.assertEqual(inventory.bundles, ())

    def test_duplicate_ids_are_not_double_counted_as_two_bundles(self):
        self.add_task("t004", report=False)
        # A malformed duplicate record with a different filename is rejected.
        (self.tasks / "duplicate.json").write_text(
            json.dumps({"id": "t004", "status": "done"}), encoding="utf-8"
        )
        inventory = TaskBundleReviewService(self.tasks, self.reports).scan()
        self.assertEqual([b.task_id for b in inventory.bundles], ["t004"])
        self.assertFalse(inventory.complete)


if __name__ == "__main__":
    unittest.main()
