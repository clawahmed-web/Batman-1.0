"""P208.43: result-share audit metadata is reachable through bounded pages."""
import tempfile
import unittest
from pathlib import Path

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore


class ResultSharePaginationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskHistoryStore(Path(self.temp.name) / "history.sqlite3", max_records=500)

    def tearDown(self):
        self.temp.cleanup()

    def _seed(self, count=237):
        for index in range(count):
            self.store.record_result_share(
                f"share-{index:03d}", f"source-{index:03d}", f"shared-{index:03d}",
                "assistant-a", "assistant-b" if index % 2 else "assistant-c",
                "awaiting_approval" if index % 3 == 0 else "completed",
            )

    def test_pages_cover_all_share_rows_without_duplicates(self):
        self._seed()
        first = self.store.list_result_shares(sender_profile="assistant-a", limit=100, offset=0)
        second = self.store.list_result_shares(sender_profile="assistant-a", limit=100, offset=100)
        third = self.store.list_result_shares(sender_profile="assistant-a", limit=100, offset=200)
        ids = [row["share_id"] for page in (first, second, third) for row in page]
        self.assertEqual((len(first), len(second), len(third)), (100, 100, 37))
        self.assertEqual(len(ids), 237)
        self.assertEqual(len(set(ids)), 237)
        self.assertEqual(self.store.count_result_shares(sender_profile="assistant-a"), 237)

    def test_page_boundaries_do_not_shift_when_share_status_changes(self):
        self._seed(120)
        first_before = [
            row["share_id"] for row in self.store.list_result_shares(
                sender_profile="assistant-a", limit=100, offset=0
            )
        ]
        self.store.update_result_share_status(first_before[-1], "interrupted")
        first_after = [
            row["share_id"] for row in self.store.list_result_shares(
                sender_profile="assistant-a", limit=100, offset=0
            )
        ]
        self.assertEqual(first_before, first_after)

    def test_share_page_offset_validation_is_strict(self):
        with self.assertRaises(ValueError):
            self.store.list_result_shares(sender_profile="assistant-a", offset=-1)
        with self.assertRaises(ValueError):
            self.store.list_result_shares(sender_profile="assistant-a", offset=True)

    def test_board_exposes_paginated_share_audit_count(self):
        self._seed(123)

        class Runtime:
            def submit(self, *args, **kwargs):
                raise AssertionError("share audit pagination must not submit tasks")

        board = AgentTaskBoard(Runtime(), "assistant-a", self.store)
        self.assertEqual(board.count_result_share_events(), 123)
        self.assertEqual(len(board.result_share_events(limit=50, offset=50)), 50)
        self.assertEqual(len(board.result_share_events(limit=50, offset=100)), 23)

    def test_task_history_keeps_live_approval_fifo_within_a_page(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        self.assertIn("live_ticket_order", source)
        self.assertIn("Preserve the live approval FIFO", source)
        self.assertIn("item.approval_state == \"active\"", source)
        self.assertIn("item.approval_state == \"queued\"", source)

    def test_ui_has_share_audit_page_navigation_and_visible_range(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        self.assertIn("self._board.count_result_share_events()", source)
        self.assertIn("limit=self._share_page_size, offset=share_offset", source)
        self.assertIn('QPushButton("← NEWER SHARES")', source)
        self.assertIn('QPushButton("OLDER SHARES →")', source)
        self.assertIn("SHARES {share_first}–{share_last} OF {total_shares}", source)


if __name__ == "__main__":
    unittest.main()
