"""P208.44: task metadata export streams every matching row atomically."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore


class StreamedTaskHistoryExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = TaskHistoryStore(self.root / "history.sqlite3", max_records=500)

    def tearDown(self):
        self.temp.cleanup()

    def _board(self, sender="assistant-a"):
        class Runtime:
            def submit(self, *args, **kwargs):
                raise AssertionError("export must not submit tasks")
        return AgentTaskBoard(Runtime(), sender, self.store)

    def test_iter_records_streams_all_rows_beyond_old_500_row_export_limit(self):
        for index in range(1007):
            self.store.record(
                f"task-{index:04d}", "assistant-a", "assistant-b", "completed",
            )
        rows = list(self.store.iter_records(
            sender_profile="assistant-a", batch_size=31,
        ))
        self.assertEqual(len(rows), 1007)
        self.assertEqual(len({row.task_id for row in rows}), 1007)

    def test_json_export_contains_all_records_and_only_metadata(self):
        for index in range(1003):
            self.store.record(
                f"task-{index:04d}", "assistant-a", "assistant-b", "completed",
            )
        target = self.root / "complete-history.json"
        count = self._board().write_history_export(
            target, format="json", batch_size=23,
        )
        payload = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(count, 1003)
        self.assertEqual(len(payload["records"]), 1003)
        self.assertEqual(payload["schema"], "batman.task-history.metadata.v3")
        self.assertEqual(
            set(payload["records"][0]),
            {"task_id", "sender_profile", "recipient_profile", "status",
             "created_at", "updated_at", "batch_id"},
        )

    def test_csv_export_sanitizes_formula_like_metadata(self):
        self.store.record(
            "task-csv", "assistant-a", "=SUM(1,1)", "completed",
        )
        target = self.root / "history.csv"
        count = self._board().write_history_export(target, format="csv")
        with target.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(count, 1)
        self.assertEqual(rows[0]["recipient_profile"], "'=SUM(1,1)")

    def test_failed_export_keeps_existing_destination_and_removes_partial_file(self):
        self.store.record("task-one", "assistant-a", "assistant-b", "completed")
        target = self.root / "existing.json"
        target.write_text("KEEP EXISTING FILE", encoding="utf-8")
        with self.assertRaises(ValueError):
            self._board().write_history_export(target, format="json", status="not-a-status")
        self.assertEqual(target.read_text(encoding="utf-8"), "KEEP EXISTING FILE")
        self.assertEqual(list(self.root.glob(".existing.json.*.partial")), [])

    def test_export_ui_uses_streaming_writer_not_bounded_string_export(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        method = source.split("    def _export_history(self):", 1)[1].split(
            "    def _delete_selected_record", 1
        )[0]
        self.assertIn("self._board.write_history_export", method)
        self.assertNotIn("self._board.export_history", method)


if __name__ == "__main__":
    unittest.main()
