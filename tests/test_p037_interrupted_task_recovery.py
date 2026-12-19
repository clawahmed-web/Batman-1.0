import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace

from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore


class RecoveryRuntime:
    def __init__(self):
        self.calls = []
        self.next_id = 0

    def submit(self, sender, recipient, payload, *, title, detail):
        self.calls.append((sender, recipient, payload, title, detail))
        self.next_id += 1
        return SimpleNamespace(
            task_id=f"new-task-{self.next_id}",
            status="awaiting_approval",
            future=Future(),
        )


class InterruptedTaskRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskHistoryStore(Path(self.temp.name) / "history.sqlite3")
        self.runtime = RecoveryRuntime()
        self.store.record("interrupted-1", "jarvis", "edith", "interrupted")
        self.board = AgentTaskBoard(self.runtime, "jarvis", self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_recovery_requires_user_supplied_text_and_creates_fresh_task(self):
        with self.assertRaises(ValueError):
            self.board.resubmit_interrupted("interrupted-1", "")
        ticket = self.board.resubmit_interrupted(
            "interrupted-1", "Please continue the analysis from my notes."
        )
        self.assertEqual(ticket.task_id, "new-task-1")
        sender, recipient, payload, title, detail = self.runtime.calls[0]
        self.assertEqual((sender, recipient), ("jarvis", "edith"))
        self.assertEqual(
            payload["task"], "Please continue the analysis from my notes."
        )
        self.assertIn("Delegated", title)
        self.assertIn("edith", detail)
        self.assertEqual(ticket.status, "awaiting_approval")
        self.assertEqual(self.store.get_record("interrupted-1").status, "resubmitted")
        with self.assertRaises(ValueError):
            self.board.resubmit_interrupted(
                "interrupted-1", "Do not submit this a second time."
            )
        self.assertEqual(len(self.runtime.calls), 1)

    def test_only_interrupted_records_can_be_resubmitted(self):
        self.store.record("completed-1", "jarvis", "edith", "completed")
        with self.assertRaises(ValueError):
            self.board.resubmit_interrupted("completed-1", "New text")
        self.assertEqual(self.runtime.calls, [])

    def test_profile_isolation_prevents_cross_profile_recovery(self):
        self.store.record("other-profile", "friday", "edith", "interrupted")
        with self.assertRaises(KeyError):
            self.board.resubmit_interrupted("other-profile", "New text")
        self.assertEqual(self.runtime.calls, [])

    def test_missing_or_unknown_history_is_rejected(self):
        with self.assertRaises(KeyError):
            self.board.resubmit_interrupted("unknown", "New text")
        self.assertEqual(self.runtime.calls, [])

    def test_resubmission_routes_through_runtime_not_direct_handler(self):
        self.board.resubmit_interrupted("interrupted-1", "User supplied replacement")
        self.assertEqual(len(self.runtime.calls), 1)
        self.assertEqual(self.runtime.calls[0][2], {"task": "User supplied replacement"})


if __name__ == "__main__":
    unittest.main()
