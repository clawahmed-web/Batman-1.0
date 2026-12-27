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
        # max_records bounds a query page, not persistence: retention is explicit now
        # (prune / clear) so a completed task is never dropped behind the user's back.
        for index in range(5):
            self.store.record(f"t{index}", "jarvis", "edith", "completed")
        self.assertLessEqual(len(self.store.list_records()), 3)
        self.assertEqual(self.store.clear(), 5)
        self.assertEqual(self.store.list_records(), ())

    def test_status_upsert_without_batch_does_not_erase_existing_batch(self):
        self.store.record("task-batch", "jarvis", "edith", "awaiting_approval", batch_id="batch-keep")
        self.store.record("task-batch", "jarvis", "edith", "completed")
        row = self.store.get_record("task-batch")
        self.assertEqual(row.status, "completed")
        self.assertEqual(row.batch_id, "batch-keep")

    def test_batch_id_is_persisted_and_searchable_without_task_content(self):
        self.store.record("t1", "jarvis", "edith", "completed", batch_id="batch-a1")
        self.store.record("t2", "jarvis", "friday", "failed", batch_id="batch-a1")
        rows = self.store.list_records(query="batch-a1")
        self.assertEqual({row.task_id for row in rows}, {"t1", "t2"})
        self.assertTrue(all(row.batch_id == "batch-a1" for row in rows))
        raw = self.path.read_bytes()
        self.assertNotIn(b"task prompt", raw)
        self.assertNotIn(b"assistant result", raw)

    def test_existing_history_database_migrates_with_null_batch_id(self):
        import sqlite3
        legacy = Path(self.temp.name) / "legacy.sqlite3"
        with sqlite3.connect(legacy) as db:
            db.execute("""
                CREATE TABLE task_history (
                    task_id TEXT PRIMARY KEY,
                    sender_profile TEXT NOT NULL,
                    recipient_profile TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            db.execute(
                "INSERT INTO task_history VALUES (?, ?, ?, ?, ?, ?)",
                ("legacy-1", "jarvis", "edith", "completed", 1.0, 1.0),
            )
        db.close()
        migrated = TaskHistoryStore(legacy)
        record = migrated.get_record("legacy-1")
        self.assertIsNotNone(record)
        self.assertIsNone(record.batch_id)
        migrated.record("new-1", "jarvis", "friday", "completed", batch_id="batch-new")
        self.assertEqual(migrated.get_record("new-1").batch_id, "batch-new")

    def test_recovery_marks_active_share_audit_events_interrupted(self):
        self.store.record_result_share(
            "share-active", "source", "share-task", "jarvis", "friday", "awaiting_approval"
        )
        self.assertEqual(self.store.recover_incomplete(), 0)
        rows = self.store.list_result_shares(sender_profile="jarvis")
        self.assertEqual(rows[0]["status"], "interrupted")

    def test_rejects_invalid_status_and_retention(self):
        with self.assertRaises(ValueError):
            self.store.record("t", "jarvis", "edith", "secret")
        with self.assertRaises(ValueError):
            self.store.prune(retention_days=0)

    def test_result_share_audit_persists_metadata_without_result_content(self):
        self.store.record("source-task", "jarvis", "edith", "completed")
        self.store.record_result_share(
            "share-1", "source-task", "share-task", "jarvis", "friday", "awaiting_approval"
        )
        rows = self.store.list_result_shares(sender_profile="jarvis")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["recipient_profile"], "friday")
        self.assertTrue(self.store.update_result_share_status("share-1", "completed"))
        self.assertEqual(
            self.store.list_result_shares(sender_profile="jarvis")[0]["status"], "completed"
        )
        self.assertFalse(self.store.update_result_share_status("missing", "failed"))

    def test_share_audit_obeys_profile_retention_and_clear_without_dropping_active_events(self):
        self.store.record_result_share(
            "share-active", "source-a", "task-a", "jarvis", "friday", "awaiting_approval"
        )
        self.store.record_result_share(
            "share-old", "source-b", "task-b", "jarvis", "edith", "completed"
        )
        with self.store._connect() as db:
            db.execute("UPDATE task_result_shares SET updated_at=0 WHERE share_id='share-old'")
        self.assertEqual(self.store.prune_for_profile("jarvis", retention_days=1), 1)
        rows = self.store.list_result_shares(sender_profile="jarvis")
        self.assertEqual([row["share_id"] for row in rows], ["share-active"])
        self.store.record_result_share(
            "share-revoked", "source-c", "task-c", "jarvis", "edith", "revoked"
        )
        self.assertEqual(self.store.clear_for_profile("jarvis"), 1)
        self.assertEqual(
            [row["share_id"] for row in self.store.list_result_shares(sender_profile="jarvis")],
            ["share-active"],
        )

    def test_clear_removes_share_audit_records_too(self):
        self.store.record_result_share(
            "share-clear", "source-task", "share-task", "jarvis", "friday", "completed"
        )
        self.assertEqual(self.store.clear(), 1)
        self.assertEqual(self.store.list_result_shares(sender_profile="jarvis"), ())

    def test_result_share_audit_is_sender_scoped_and_rejects_invalid_metadata(self):
        self.store.record_result_share(
            "share-1", "source-task", "share-task", "jarvis", "friday", "awaiting_approval"
        )
        self.assertEqual(self.store.list_result_shares(sender_profile="other"), ())
        with self.assertRaises(ValueError):
            self.store.record_result_share(
                "share-2", "source-task", "share-task", "jarvis", "friday", "unknown"
            )
        with self.assertRaises(ValueError):
            self.store.record_result_share(
                "share-3", "source-task", "share-task", "jarvis", "x" * 129, "failed"
            )


if __name__ == "__main__":
    unittest.main()
