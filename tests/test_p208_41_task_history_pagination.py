"""P208.41: every persisted task-history row is reachable through bounded pages."""
import tempfile
import unittest
from pathlib import Path

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore


class TaskHistoryPaginationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskHistoryStore(Path(self.temp.name) / "history.sqlite3", max_records=500)

    def tearDown(self):
        self.temp.cleanup()

    def _seed(self, count=237):
        for index in range(count):
            self.store.record(
                f"task-{index:03d}", "assistant-a",
                "assistant-b" if index % 2 else "assistant-c",
                "completed" if index % 3 else "failed",
                batch_id=f"batch-{index // 10:03d}",
            )

    def test_offset_pages_cover_every_record_without_duplicates(self):
        self._seed()
        first = self.store.list_records(sender_profile="assistant-a", limit=100, offset=0)
        second = self.store.list_records(sender_profile="assistant-a", limit=100, offset=100)
        third = self.store.list_records(sender_profile="assistant-a", limit=100, offset=200)
        ids = [row.task_id for page in (first, second, third) for row in page]
        self.assertEqual((len(first), len(second), len(third)), (100, 100, 37))
        self.assertEqual(len(ids), 237)
        self.assertEqual(len(set(ids)), 237)
        self.assertEqual(self.store.count_records(sender_profile="assistant-a"), 237)

    def test_count_and_pages_apply_identical_search_and_status_filters(self):
        self._seed()
        kwargs = dict(sender_profile="assistant-a", query="assistant-b", status="completed")
        count = self.store.count_records(**kwargs)
        rows = self.store.list_records(**kwargs, limit=500, offset=0)
        self.assertEqual(count, len(rows))
        self.assertTrue(all(row.recipient_profile == "assistant-b" for row in rows))
        self.assertTrue(all(row.status == "completed" for row in rows))

    def test_page_order_does_not_shift_when_status_updates_change_updated_at(self):
        self._seed(120)
        first_before = [row.task_id for row in self.store.list_records(limit=100, offset=0)]
        self.store.set_status(first_before[-1], "interrupted")
        first_after = [row.task_id for row in self.store.list_records(limit=100, offset=0)]
        self.assertEqual(first_before, first_after)

    def test_offset_validation_is_strict(self):
        with self.assertRaises(ValueError):
            self.store.list_records(limit=10, offset=-1)
        with self.assertRaises(ValueError):
            self.store.list_records(limit=10, offset=True)

    def test_board_exposes_page_and_total_count_for_its_sender(self):
        self._seed(123)

        class Runtime:
            def submit(self, *args, **kwargs):
                raise AssertionError("pagination must not submit tasks")

        board = AgentTaskBoard(Runtime(), "assistant-a", self.store)
        self.assertEqual(board.count_history(), 123)
        self.assertEqual(len(board.search_history(limit=50, offset=50)), 50)
        self.assertEqual(len(board.search_history(limit=50, offset=100)), 23)

    def test_ui_uses_database_pagination_and_has_navigation_controls(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        self.assertIn("self._board.count_history(query, status=status)", source)
        self.assertIn("limit=self._history_page_size, offset=offset", source)
        self.assertIn('QPushButton("← NEWER")', source)
        self.assertIn('QPushButton("OLDER →")', source)
        self.assertIn("self._history_page = 0", source)


if __name__ == "__main__":
    unittest.main()
