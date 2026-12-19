import unittest
from concurrent.futures import Future
from types import SimpleNamespace

from core.agent_task_board import AgentTaskBoard


class FakeRuntime:
    def __init__(self):
        self.calls = []
        self.cancelled = []
    def cancel(self, task_id):
        self.cancelled.append(task_id)
        return True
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

    def test_cancel_delegates_only_through_runtime(self):
        self.board.submit("edith", "Do work")
        self.assertTrue(self.board.cancel("task-001"))
        self.assertEqual(self.runtime.cancelled, ["task-001"])

    def test_retry_requires_terminal_failure_and_creates_new_ticket(self):
        self.board.submit("edith", "Do work")
        self.runtime.ticket.status = "failed"
        self.runtime.ticket.future.set_result("It failed: unavailable")
        retried = self.board.retry("task-001")
        self.assertEqual(retried.task_id, "task-001")
        self.assertEqual(len(self.runtime.calls), 2)

    def test_retry_is_blocked_while_approval_is_pending(self):
        self.board.submit("edith", "Do work")
        with self.assertRaises(ValueError):
            self.board.retry("task-001")

    def test_cleanup_removes_only_old_terminal_tasks(self):
        self.board.submit("edith", "Do work")
        self.runtime.ticket.status = "completed"
        self.runtime.ticket.future.set_result("Finished")
        recipient, ticket, task, _created = self.board._tickets["task-001"]
        self.board._tickets["task-001"] = (recipient, ticket, task, 0.0)
        self.assertEqual(self.board.cleanup_stale(max_age_seconds=1), 1)
        self.assertEqual(self.board.snapshots(), ())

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


    def test_tracks_pending_tasks_for_two_different_assistants(self):
        from concurrent.futures import Future

        class MultiRuntime:
            def __init__(self):
                self.calls = []
            def submit(self, sender, recipient, payload, *, title, detail):
                self.calls.append((sender, recipient, payload))
                future = Future()
                return SimpleNamespace(
                    task_id=f"task-{len(self.calls):03d}",
                    status="awaiting_approval",
                    future=future,
                )
            def cancel(self, _task_id):
                return False

        runtime = MultiRuntime()
        board = AgentTaskBoard(runtime, "jarvis")
        board.submit("edith", "Summarize the first item")
        board.submit("friday", "Check the second item")
        snapshots = board.snapshots()
        self.assertEqual({row.recipient for row in snapshots}, {"edith", "friday"})
        self.assertEqual({row.status for row in snapshots}, {"awaiting_approval"})
        self.assertEqual([call[1] for call in runtime.calls], ["edith", "friday"])


if __name__ == "__main__":
    unittest.main()
