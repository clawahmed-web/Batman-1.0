import tempfile
import unittest
from pathlib import Path

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore


class HistoryRuntime:
    def submit(self, *args, **kwargs):
        raise AssertionError("history operations must not submit tasks")


class TaskHistorySearchDeleteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskHistoryStore(Path(self.temp.name) / "history.sqlite3")
        self.store.record("j-001", "jarvis", "edith", "completed")
        self.store.record("j-002", "jarvis", "friday", "failed")
        self.store.record("f-001", "friday", "edith", "completed")
        self.store.record("j-active", "jarvis", "edith", "running")
        self.board = AgentTaskBoard(HistoryRuntime(), "jarvis", self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_search_is_sender_scoped_and_matches_id_or_recipient(self):
        rows = self.board.search_history("edith")
        self.assertEqual({row.task_id for row in rows}, {"j-001", "j-active"})
        self.assertNotIn("f-001", {row.task_id for row in rows})
        self.assertTrue(all(row.sender_profile == "jarvis" for row in rows))

    def test_status_filter_and_query_are_combined(self):
        rows = self.board.search_history("", status="failed")
        self.assertEqual([row.task_id for row in rows], ["j-002"])

    def test_delete_owned_terminal_record(self):
        self.assertTrue(self.board.delete_history_record("j-001"))
        self.assertIsNone(self.store.get_record("j-001"))

    def test_cannot_delete_active_or_other_profile_record(self):
        self.assertFalse(self.board.delete_history_record("j-active"))
        self.assertFalse(self.board.delete_history_record("f-001"))
        self.assertIsNotNone(self.store.get_record("j-active"))
        self.assertIsNotNone(self.store.get_record("f-001"))

    def test_clear_history_is_profile_scoped_and_preserves_active(self):
        removed = self.board.clear_history()
        self.assertEqual(removed, 2)
        self.assertIsNone(self.store.get_record("j-001"))
        self.assertIsNone(self.store.get_record("j-002"))
        self.assertIsNotNone(self.store.get_record("j-active"))
        self.assertIsNotNone(self.store.get_record("f-001"))

    def test_unknown_record_is_not_deleted(self):
        self.assertFalse(self.board.delete_history_record("missing"))


if __name__ == "__main__":
    unittest.main()


class TaskHistoryExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskHistoryStore(Path(self.temp.name) / "history.sqlite3")
        self.store.record("j-001", "jarvis", "edith", "completed", batch_id="batch-export")
        self.store.record("f-001", "friday", "edith", "completed")
        self.board = AgentTaskBoard(HistoryRuntime(), "jarvis", self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_json_export_contains_only_owned_metadata(self):
        import json
        payload = json.loads(self.board.export_history(format="json"))
        self.assertEqual(payload["schema"], "batman.task-history.metadata.v2")
        self.assertEqual([row["task_id"] for row in payload["records"]], ["j-001"])
        self.assertEqual(payload["records"][0]["batch_id"], "batch-export")
        self.assertEqual(set(payload["records"][0]), {
            "task_id", "sender_profile", "recipient_profile", "status", "created_at", "updated_at", "batch_id"
        })
        self.assertNotIn("task", payload["records"][0])
        self.assertNotIn("result", payload["records"][0])

    def test_csv_export_contains_only_owned_metadata(self):
        import csv
        import io
        rows = list(csv.DictReader(io.StringIO(self.board.export_history(format="csv"))))
        self.assertEqual([row["task_id"] for row in rows], ["j-001"])
        self.assertEqual(rows[0]["batch_id"], "batch-export")
        self.assertEqual(set(rows[0]), {
            "task_id", "sender_profile", "recipient_profile", "status", "created_at", "updated_at", "batch_id"
        })

    def test_export_rejects_unknown_format(self):
        with self.assertRaises(ValueError):
            self.board.export_history(format="xml")
