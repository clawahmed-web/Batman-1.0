import unittest
from concurrent.futures import Future
from types import SimpleNamespace

from core.agent_task_board import AgentTaskBoard


class FakeRuntime:
    def __init__(self):
        self.calls = []
    def submit(self, sender, recipient, payload, *, title, detail):
        self.calls.append((sender, recipient, payload, title, detail))
        future = Future()
        ticket = SimpleNamespace(task_id="task-001", status="awaiting_approval", future=future)
        self.ticket = ticket
        return ticket


class AgentTaskBoardTests(unittest.TestCase):
    def setUp(self):
        self.runtime = FakeRuntime()
        self.board = AgentTaskBoard(self.runtime, "jarvis")

    def test_submit_routes_text_task_through_runtime(self):
        ticket = self.board.submit("edith", "  Summarize this  ")
        self.assertIs(ticket, self.runtime.ticket)
        sender, recipient, payload, title, detail = self.runtime.calls[0]
        self.assertEqual((sender, recipient, payload["task"]), ("jarvis", "edith", "Summarize this"))
        self.assertIn("Delegated", title)
        self.assertIn("edith", detail)

    def test_rejects_empty_and_oversized_tasks_before_runtime(self):
        for task in ("", "  ", "x" * 8001):
            with self.assertRaises(ValueError):
                self.board.submit("edith", task)
        self.assertEqual(self.runtime.calls, [])

    def test_requires_recipient(self):
        with self.assertRaises(ValueError):
            self.board.submit("", "Do work")

    def test_snapshot_exposes_pending_status_without_result(self):
        self.board.submit("edith", "Do work")
        row, = self.board.snapshots()
        self.assertEqual(row.status, "awaiting_approval")
        self.assertEqual(row.result, "")

    def test_snapshot_surfaces_result_or_permission_denial(self):
        self.board.submit("edith", "Do work")
        self.runtime.ticket.status = "completed"
        self.runtime.ticket.future.set_result("Finished")
        row, = self.board.snapshots()
        self.assertEqual((row.status, row.result), ("completed", "Finished"))


if __name__ == "__main__":
    unittest.main()
