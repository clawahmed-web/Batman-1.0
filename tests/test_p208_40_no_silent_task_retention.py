"""P208.40: verify no automatic task/history retention deletes data."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore
from core.tasks.store import TaskStore


class TaskStoreNoSilentRetentionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "tasks"
        self.store = TaskStore(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_more_than_100_finished_tasks_are_preserved(self):
        for index in range(125):
            task_id = f"finished-{index:03d}"
            self.store.create({
                "id": task_id, "status": "done", "created": index,
                "events": [],
            })
            self.store.save_turns(task_id, [{"role": "assistant", "text": str(index)}])
            self.store.workdir(task_id).mkdir(exist_ok=True)
            (self.store.workdir(task_id) / "result.txt").write_text(str(index), encoding="utf-8")

        self.assertEqual(len(self.store.all()), 125)
        self.assertEqual(len(list(self.root.glob("*.json"))), 250)
        self.assertTrue((self.root / "finished-000" / "result.txt").is_file())
        self.assertTrue((self.root / "finished-124" / "result.txt").is_file())

    def test_legacy_prune_hook_is_a_noop(self):
        for index in range(105):
            self.store.create({"id": f"task-{index:03d}", "status": "done", "created": index})
        self.assertEqual(self.store._prune(), 0)
        self.assertEqual(len(self.store.all()), 105)

    def test_event_history_is_not_truncated_at_200(self):
        self.store.create({"id": "events-001", "status": "running", "created": 1, "events": []})
        events = [{"event": index} for index in range(275)]
        result = self.store.mutate("events-001", lambda task: task.update(events=events))
        self.assertEqual(len(result["events"]), 275)
        self.assertEqual(len(self.store.get("events-001")["events"]), 275)


class TaskHistoryStoreNoSilentRetentionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "history.sqlite3"
        self.store = TaskHistoryStore(self.db_path, max_records=2)

    def tearDown(self):
        self.temp.cleanup()

    def _counts(self):
        # A plain sqlite3 context manager commits but does not close, which keeps the
        # file locked on Windows and makes the temporary directory cleanup fail.
        db = sqlite3.connect(self.db_path)
        try:
            tasks = db.execute("SELECT COUNT(*) FROM task_history").fetchone()[0]
            shares = db.execute("SELECT COUNT(*) FROM task_result_shares").fetchone()[0]
        finally:
            db.close()
        return tasks, shares

    def test_task_history_records_are_not_pruned_on_write(self):
        for index in range(7):
            self.store.record(
                f"task-{index}", "assistant-a", "assistant-b", "completed"
            )
        self.assertEqual(self._counts()[0], 7)

    def test_result_share_audit_records_are_not_pruned_on_write(self):
        for index in range(7):
            self.store.record_result_share(
                f"share-{index}", f"source-{index}", f"shared-{index}",
                "assistant-a", "assistant-b", "completed",
            )
        self.assertEqual(self._counts()[1], 7)

    def test_explicit_manual_prune_remains_available(self):
        self.store.record("old-task", "assistant-a", "assistant-b", "completed")
        db = sqlite3.connect(self.db_path)
        try:
            db.execute("UPDATE task_history SET updated_at=1 WHERE task_id='old-task'")
            db.commit()
        finally:
            db.close()
        removed = self.store.prune(retention_days=1)
        self.assertEqual(removed, 1)
        self.assertEqual(self._counts()[0], 0)


class AgentTaskBoardNoSilentCleanupTests(unittest.TestCase):
    def test_stale_cleanup_is_a_noop_and_keeps_persistent_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            store = TaskHistoryStore(Path(temp) / "board.sqlite3")
            store.record("older-task", "assistant-a", "assistant-b", "completed")

            class Runtime:
                def submit(self, *args, **kwargs):
                    raise AssertionError("submit must not be called")

            board = AgentTaskBoard(Runtime(), "assistant-a", store)
            self.assertEqual(board.cleanup_stale(max_age_seconds=1), 0)
            self.assertIsNotNone(store.get_record("older-task"))


class TaskHistoryRetentionUiTests(unittest.TestCase):
    def test_bulk_retention_requires_confirmation(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        method = source.split("    def _prune_history(self):", 1)[1].split(
            "    def _clear_history(self):", 1
        )[0]
        self.assertIn("QMessageBox.question", method)
        self.assertIn("if answer != QMessageBox.StandardButton.Yes", method)
        self.assertIn("self._board.prune_history", method)

    def test_periodic_panel_refresh_does_not_call_stale_cleanup(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        refresh = source.split("    def refresh(self):", 1)[1].split(
            "    def _select_batch", 1
        )[0]
        self.assertNotIn("cleanup_stale", refresh)


if __name__ == "__main__":
    unittest.main()
