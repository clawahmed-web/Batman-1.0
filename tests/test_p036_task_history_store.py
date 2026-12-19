import tempfile
import unittest
from pathlib import Path

from core.task_history_store import TaskHistoryStore


class TaskHistoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "history.sqlite3"
        self.store = TaskHistoryStore(self.path, max_records=3)

    def tearDown(self):
        self.temp.cleanup()

    def test_persists_only_metadata_and_reopens(self):
        self.store.record("t1", "jarvis", "edith", "awaiting_approval")
        reopened = TaskHistoryStore(self.path)
        rows = reopened.list_records()
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0].task_id, rows[0].status), ("t1", "interrupted"))
        raw = self.path.read_bytes()
        self.assertNotIn(b"private task payload", raw)
        self.assertNotIn(b"provider answer", raw)

    def test_status_updates_and_unknown_id(self):
        self.store.record("t1", "jarvis", "edith", "running")
        self.assertTrue(self.store.set_status("t1", "completed"))
        self.assertFalse(self.store.set_status("missing", "failed"))
        self.assertEqual(self.store.list_records()[0].status, "completed")

    def test_recovery_marks_only_nonterminal_tasks(self):
        self.store.record("active", "jarvis", "edith", "running")
        self.store.record("done", "jarvis", "edith", "completed")
        self.assertEqual(self.store.recover_incomplete(), 1)
        states = {r.task_id: r.status for r in self.store.list_records()}
        self.assertEqual(states, {"active": "interrupted", "done": "completed"})

    def test_retention_does_not_delete_active_tasks(self):
        self.store.record("active", "jarvis", "edith", "running")
        self.store.record("old", "jarvis", "edith", "completed")
        with self.store._connect() as db:
            db.execute("UPDATE task_history SET updated_at=0 WHERE task_id IN ('active','old')")
        self.assertEqual(self.store.prune(retention_days=1), 1)
        self.assertEqual([r.task_id for r in self.store.list_records()], ["active"])

    def test_clear_and_bounded_history(self):
        for index in range(5):
            self.store.record(f"t{index}", "jarvis", "edith", "completed")
        self.assertLessEqual(len(self.store.list_records()), 3)
        self.assertEqual(self.store.clear(), 3)
        self.assertEqual(self.store.list_records(), ())

    def test_rejects_invalid_status_and_retention(self):
        with self.assertRaises(ValueError):
            self.store.record("t", "jarvis", "edith", "secret")
        with self.assertRaises(ValueError):
            self.store.prune(retention_days=0)


if __name__ == "__main__":
    unittest.main()
