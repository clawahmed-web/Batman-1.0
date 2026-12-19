import unittest
from concurrent.futures import Future
from unittest.mock import patch

from core.agent_runtime import AgentTaskRuntime, TaskTicket


class RuntimeCancellationTests(unittest.TestCase):
    def setUp(self):
        self.runtime = AgentTaskRuntime(max_workers=1, max_outstanding=4)
        self.addCleanup(self.runtime.close, wait=False)

    def test_cancel_only_resolves_a_task_waiting_for_approval(self):
        ticket = TaskTicket("waiting-1", "awaiting_approval", Future())
        self.runtime._tickets[ticket.task_id] = ticket
        self.runtime._permission_requests[ticket.task_id] = "permission-1"
        with patch("core.agent_runtime.permissions.resolve_request", return_value=True) as resolve:
            self.assertTrue(self.runtime.cancel(ticket.task_id))
        resolve.assert_called_once_with("permission-1", "deny")
        self.assertIn(ticket.task_id, self.runtime._cancel_requested)

    def test_running_task_cannot_be_force_cancelled(self):
        ticket = TaskTicket("running-1", "running", Future())
        self.runtime._tickets[ticket.task_id] = ticket
        self.runtime._permission_requests[ticket.task_id] = "permission-2"
        with patch("core.agent_runtime.permissions.resolve_request") as resolve:
            self.assertFalse(self.runtime.cancel(ticket.task_id))
        resolve.assert_not_called()

    def test_unknown_or_finished_task_cannot_be_cancelled(self):
        self.assertFalse(self.runtime.cancel("missing"))
        ticket = TaskTicket("finished-1", "completed", Future())
        ticket.future.set_result("done")
        self.runtime._tickets[ticket.task_id] = ticket
        self.assertFalse(self.runtime.cancel(ticket.task_id))


if __name__ == "__main__":
    unittest.main()
