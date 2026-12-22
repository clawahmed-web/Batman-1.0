"""P208.45: complete result-share audit metadata export is streamed and atomic."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore


class StreamedShareAuditExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = TaskHistoryStore(self.root / "history.sqlite3", max_records=500)

    def tearDown(self):
        self.temp.cleanup()

    def _seed(self, count=1007):
        for index in range(count):
            self.store.record_result_share(
                f"share-{index:04d}", f"source-{index:04d}",
                f"target-{index:04d}", "assistant-a",
                "assistant-b" if index % 2 else "assistant-c",
                "completed" if index % 3 else "awaiting_approval",
            )

    def _board(self):
        class Runtime:
            def submit(self, *args, **kwargs):
                raise AssertionError("audit export must not submit tasks")
        return AgentTaskBoard(Runtime(), "assistant-a", self.store)

    def test_iterator_streams_all_rows_beyond_one_thousand(self):
        self._seed()
        rows = list(self.store.iter_result_shares(
            sender_profile="assistant-a", batch_size=37,
        ))
        self.assertEqual(len(rows), 1007)
        self.assertEqual(len({row["share_id"] for row in rows}), 1007)

    def test_json_export_is_complete_sender_scoped_and_metadata_only(self):
        self._seed(1003)
        self.store.record_result_share(
            "other-profile-share", "source-x", "target-x",
            "assistant-z", "assistant-a", "completed",
        )
        target = self.root / "shares.json"
        count = self._board().write_result_share_export(
            target, format="json", batch_size=29,
        )
        payload = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(count, 1003)
        self.assertEqual(len(payload["records"]), 1003)
        self.assertEqual(payload["schema"], "batman.result-share-audit.metadata.v1")
        self.assertEqual(payload["sender_profile"], "assistant-a")
        self.assertEqual(
            set(payload["records"][0]),
            {"share_id", "source_task_id", "share_task_id", "sender_profile",
             "recipient_profile", "status", "created_at", "updated_at"},
        )

    def test_csv_export_sanitizes_formula_like_metadata(self):
        self.store.record_result_share(
            "share-csv", "source-csv", "target-csv",
            "assistant-a", "=HYPERLINK(\"https://example.invalid\")",
            "completed",
        )
        target = self.root / "shares.csv"
        count = self._board().write_result_share_export(target, format="csv")
        with target.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(count, 1)
        self.assertTrue(rows[0]["recipient_profile"].startswith("'="))

    def test_failed_export_preserves_existing_destination_and_removes_partial(self):
        self._seed(1)
        target = self.root / "existing.json"
        target.write_text("KEEP THIS FILE", encoding="utf-8")
        with self.assertRaises(ValueError):
            self._board().write_result_share_export(target, format="xml")
        self.assertEqual(target.read_text(encoding="utf-8"), "KEEP THIS FILE")
        self.assertEqual(list(self.root.glob(".existing.json.*.partial")), [])

    def test_export_rejects_invalid_batch_size_and_missing_store(self):
        with self.assertRaises(ValueError):
            self.store.iter_result_shares(sender_profile="assistant-a", batch_size=0).__next__()
        class Runtime:
            def submit(self, *args, **kwargs):
                return None
        board = AgentTaskBoard(Runtime(), "assistant-a")
        with self.assertRaises(RuntimeError):
            board.write_result_share_export(self.root / "no-store.json")

    def test_exports_refuse_to_replace_the_live_task_history_database(self):
        self.store.record("task-db-guard", "assistant-a", "assistant-b", "completed")
        database_path = self.store.path
        before = database_path.read_bytes()
        board = self._board()
        with self.assertRaisesRegex(ValueError, "cannot be the task-history database"):
            board.write_history_export(database_path, format="json")
        with self.assertRaisesRegex(ValueError, "cannot be the task-history database"):
            board.write_result_share_export(database_path, format="json")
        self.assertEqual(database_path.read_bytes(), before)

    def test_desktop_ui_wires_explicit_share_audit_export(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "agent_tasks.py"
        ).read_text(encoding="utf-8")
        self.assertIn('QPushButton("EXPORT SHARE AUDIT")', source)
        method = source.split("    def _export_share_audit(self):", 1)[1].split(
            "    def _delete_selected_record", 1
        )[0]
        self.assertIn("self._board.write_result_share_export", method)
        self.assertIn("Export result-share audit metadata", source)


if __name__ == "__main__":
    unittest.main()
