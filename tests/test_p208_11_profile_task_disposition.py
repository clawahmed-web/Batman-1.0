"""P208.11 profile-scoped delegated-task disposition metadata tests."""
import json
import tempfile
import unittest
from pathlib import Path

from core.task_history_store import TaskHistoryStore


class ProfileTaskDispositionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskHistoryStore(Path(self.temp.name) / "tasks.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def test_inventory_counts_tasks_where_profile_is_sender_or_recipient(self):
        self.store.record("task-a", "custom_one", "jarvis", "running")
        self.store.record("task-b", "jarvis", "custom_one", "completed")
        self.store.record("task-c", "edith", "friday", "completed")
        inventory = self.store.profile_inventory("custom_one")
        self.assertEqual(inventory["task_record_count"], 2)
        self.assertEqual(inventory["active_task_count"], 1)
        self.assertEqual(inventory["task_status_counts"]["completed"], 1)

    def test_inventory_counts_result_shares_on_both_sides(self):
        self.store.record_result_share(
            "share-a", "task-a", "task-b", "custom_one", "jarvis", "awaiting_approval"
        )
        self.store.record_result_share(
            "share-b", "task-c", "task-d", "edith", "custom_one", "completed"
        )
        inventory = self.store.profile_inventory("custom_one")
        self.assertEqual(inventory["result_share_count"], 2)
        self.assertEqual(inventory["active_result_share_count"], 1)

    def test_profile_export_contains_all_related_metadata_only(self):
        self.store.record("sent", "custom_one", "jarvis", "completed")
        self.store.record("received", "edith", "custom_one", "failed")
        self.store.record("unrelated", "edith", "friday", "completed")
        self.store.record_result_share(
            "share-1", "sent", "received-share", "jarvis", "custom_one", "completed"
        )
        payload = json.loads(self.store.export_profile_metadata("custom_one"))
        self.assertEqual(payload["profile_id"], "custom_one")
        self.assertEqual({row["task_id"] for row in payload["tasks"]}, {"sent", "received"})
        self.assertEqual(len(payload["result_shares"]), 1)
        self.assertNotIn("task_text", payload)
        self.assertNotIn("result", payload)

    def test_active_task_is_not_mistaken_for_disposed_history(self):
        self.store.record("active", "jarvis", "custom_one", "awaiting_approval")
        inventory = self.store.profile_inventory("custom_one")
        self.assertGreater(inventory["active_task_count"], 0)

    def test_empty_profile_inventory_is_zeroed(self):
        inventory = self.store.profile_inventory("custom_one")
        self.assertEqual(inventory["task_record_count"], 0)
        self.assertEqual(inventory["active_task_count"], 0)
        self.assertEqual(inventory["result_share_count"], 0)
        self.assertEqual(inventory["active_result_share_count"], 0)


if __name__ == "__main__":
    unittest.main()
