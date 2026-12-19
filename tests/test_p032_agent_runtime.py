import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths
from core.assistant_profiles import initialize_profiles
from core.agent_hub import AgentHub, AgentEnvelope
from core.agent_runtime import AgentTaskRuntime


class AgentTaskRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(root)}).start()
        initialize_profiles()
        self.hub = AgentHub()
        self.runtime = AgentTaskRuntime(self.hub, max_workers=2, max_outstanding=3)
        self.addCleanup(lambda: self.runtime.close(wait=True))

    def test_task_waits_for_consent_then_completes(self):
        received = []
        self.runtime.register("edith", lambda envelope: received.append(envelope) or "done")
        captured = {}
        with patch("core.agent_hub.permissions.request_share",
                   side_effect=lambda **kw: captured.update(kw) or "approval_pending"):
            ticket = self.runtime.submit("jarvis", "edith", {"task": "summarize"},
                                         title="Delegate summary",
                                         detail="Send the selected task to EDITH")
        self.assertEqual(ticket.status, "awaiting_approval")
        self.assertFalse(ticket.future.done())
        self.assertEqual(captured["scope"], "tasks")
        result = captured["run"]()
        captured["report"](result)
        self.assertEqual(ticket.future.result(timeout=2), "done")
        self.assertEqual(ticket.status, "completed")
        self.assertEqual(received[0], AgentEnvelope(
            "jarvis", "edith", "task", {"task": "summarize"}))

    def test_two_approved_tasks_execute_concurrently_with_bounded_workers(self):
        entered = 0
        lock = threading.Lock()
        both_entered = threading.Event()
        release = threading.Event()

        def handler(envelope):
            nonlocal entered
            with lock:
                entered += 1
                if entered == 2:
                    both_entered.set()
            if not release.wait(3):
                raise TimeoutError("concurrency barrier timed out")
            return envelope.payload["task"]

        self.runtime.register("edith", handler)

        def approved(**kw):
            def worker():
                try:
                    result = kw["run"]()
                except Exception as exc:
                    result = f"It failed: {exc}"
                kw["report"](result)
            threading.Thread(target=worker, daemon=True).start()
            return "allowed_by_grant"

        with patch("core.agent_hub.permissions.request_share", side_effect=approved):
            first = self.runtime.submit("jarvis", "edith", {"task": "one"},
                                        title="Task one", detail="First task")
            second = self.runtime.submit("friday", "edith", {"task": "two"},
                                         title="Task two", detail="Second task")
        self.assertTrue(both_entered.wait(2), "both tasks should occupy separate workers")
        release.set()
        self.assertEqual(first.future.result(timeout=3), "one")
        self.assertEqual(second.future.result(timeout=3), "two")

    def test_queue_capacity_is_bounded_and_denial_completes_future(self):
        self.runtime.register("edith", lambda _envelope: "done")
        pending = []
        with patch("core.agent_hub.permissions.request_share",
                   side_effect=lambda **kw: pending.append(kw) or "approval_pending"):
            first = self.runtime.submit("jarvis", "edith", {"task": "1"},
                                        title="One", detail="Task one")
            second = self.runtime.submit("friday", "edith", {"task": "2"},
                                         title="Two", detail="Task two")
            third = self.runtime.submit("vision", "edith", {"task": "3"},
                                        title="Three", detail="Task three")
            with self.assertRaisesRegex(RuntimeError, "queue is full"):
                self.runtime.submit("ultron", "edith", {"task": "4"},
                                    title="Four", detail="Task four")
        pending[0]["on_cancel"]()
        self.assertEqual(first.status, "denied")
        with self.assertRaises(PermissionError):
            first.future.result(timeout=1)
        self.assertEqual(second.status, "awaiting_approval")
        self.assertEqual(third.status, "awaiting_approval")


    def test_close_resolves_tasks_waiting_for_consent(self):
        self.runtime.register("edith", lambda _envelope: "done")
        captured = {}
        with patch("core.agent_hub.permissions.request_share",
                   side_effect=lambda **kw: captured.update(kw) or "approval_pending"):
            ticket = self.runtime.submit("jarvis", "edith", {"task": "pending"},
                                         title="Pending task", detail="Awaiting approval")
        self.assertEqual(ticket.status, "awaiting_approval")
        self.runtime.close()
        self.assertEqual(ticket.status, "cancelled")
        with self.assertRaisesRegex(RuntimeError, "closed before execution"):
            ticket.future.result(timeout=1)

    def test_closed_runtime_rejects_new_tasks(self):
        self.runtime.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            self.runtime.submit("jarvis", "edith", {"task": "x"},
                                title="Task", detail="Task details")


if __name__ == "__main__":
    unittest.main()
