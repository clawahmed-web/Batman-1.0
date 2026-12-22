"""Approval/revocation race coverage for the real task runtime and consent gate."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths, permissions
from core.agent_hub import AgentHub
from core.agent_runtime import AgentTaskRuntime
from core.assistant_profiles import initialize_profiles


class AgentRuntimeRevocationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="batman-p103-runtime-")
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self._patches = [
            patch.object(paths, "_SOURCE_ROOT", root / "Batman"),
            patch.object(paths, "is_compiled", return_value=False),
            patch.dict("os.environ", {"LOCALAPPDATA": str(root)}),
        ]
        for item in self._patches:
            item.start()
            self.addCleanup(item.stop)
        initialize_profiles()
        permissions._pending.clear()
        permissions._active_request_id = ""
        permissions._displayed_request_id = ""
        permissions._transitioning = False
        self.shown = []
        permissions.bind(
            show=lambda *args: self.shown.append(args),
            hide=lambda: None,
            log=lambda _message: None,
        )
        self.addCleanup(lambda: permissions.bind(None, None, None))
        self.addCleanup(permissions._pending.clear)
        self.addCleanup(lambda: setattr(permissions, "_active_request_id", ""))
        self.addCleanup(lambda: setattr(permissions, "_displayed_request_id", ""))
        self.addCleanup(lambda: setattr(permissions, "_transitioning", False))

    def _runtime_and_ticket(self, calls):
        hub = AgentHub()
        hub.register("edith", lambda envelope: calls.append(envelope.payload["task"]) or "done")
        runtime = AgentTaskRuntime(hub, max_workers=1, max_outstanding=2)
        self.addCleanup(runtime.close)
        ticket = runtime.submit(
            "jarvis", "edith", {"task": "race-safe"}, 
            title="Share a task", detail="Run only after this exact approval."
        )
        self.assertEqual(ticket.status, "awaiting_approval")
        self.assertTrue(self.shown)
        return runtime, ticket, self.shown[-1][0]

    def test_approval_and_revocation_race_has_exactly_one_winner(self):
        # Repeated barrier races exercise the actual permissions._pending
        # atomic pop and AgentTaskRuntime.cancel callback path.
        for _ in range(40):
            calls = []
            runtime, ticket, request_id = self._runtime_and_ticket(calls)
            barrier = threading.Barrier(3)
            outcomes = {}

            def approve():
                barrier.wait()
                outcomes["approve"] = permissions.resolve_request(request_id, "once")

            def revoke():
                barrier.wait()
                outcomes["revoke"] = runtime.cancel(ticket.task_id)

            approver = threading.Thread(target=approve)
            revoker = threading.Thread(target=revoke)
            approver.start()
            revoker.start()
            barrier.wait()
            approver.join(2)
            revoker.join(2)
            self.assertFalse(approver.is_alive())
            self.assertFalse(revoker.is_alive())
            self.assertEqual(sum(bool(value) for value in outcomes.values()), 1)

            if outcomes["revoke"]:
                self.assertEqual(ticket.status, "cancelled")
                with self.assertRaises(PermissionError):
                    ticket.future.result(timeout=1)
                self.assertEqual(calls, [])
            else:
                self.assertTrue(outcomes["approve"])
                self.assertEqual(ticket.future.result(timeout=2), "done")
                self.assertEqual(calls, ["race-safe"])
                self.assertNotIn(ticket.task_id, runtime._permission_requests)
            runtime.close()

    def test_runtime_reports_active_and_queued_approval_state(self):
        calls = []
        runtime, first, first_request = self._runtime_and_ticket(calls)
        second = runtime.submit(
            "friday", "edith", {"task": "queue-state"},
            title="Queued task", detail="Must wait for the first consent."
        )
        self.assertEqual(runtime.approval_state(first.task_id), "active")
        self.assertEqual(runtime.approval_state(second.task_id), "queued")

        self.assertTrue(permissions.resolve_request(first_request, "once"))
        self.assertEqual(first.future.result(timeout=2), "done")
        self.assertEqual(runtime.approval_state(first.task_id), "none")
        self.assertEqual(runtime.approval_state(second.task_id), "active")

        self.assertTrue(runtime.cancel(second.task_id))
        self.assertEqual(runtime.approval_state(second.task_id), "none")

    def test_cancel_queued_includes_request_registered_before_submit_returns(self):
        calls = []
        hub = AgentHub()
        hub.register("edith", lambda envelope: calls.append(envelope.payload["task"]) or "done")
        runtime = AgentTaskRuntime(hub, max_workers=1, max_outstanding=3)
        self.addCleanup(runtime.close)
        first = runtime.submit(
            "jarvis", "edith", {"task": "visible"},
            title="Visible task", detail="Keep this approval visible."
        )
        self.assertEqual(runtime.approval_state(first.task_id), "active")

        entered = threading.Event()
        release = threading.Event()
        original_transfer = hub.transfer

        def delayed_transfer(*args, **kwargs):
            status = original_transfer(*args, **kwargs)
            entered.set()
            if not release.wait(2):
                raise TimeoutError("test did not release the submit handoff")
            return status

        hub.transfer = delayed_transfer
        submitted = {}
        worker = threading.Thread(target=lambda: submitted.setdefault(
            "ticket", runtime.submit(
                "friday", "edith", {"task": "registered-but-submitting"},
                title="Queued task", detail="Cancel while submit is returning."
            )
        ))
        worker.start()
        self.assertTrue(entered.wait(2))
        second = next(ticket for ticket in runtime._tickets.values()
                      if ticket.task_id != first.task_id)
        self.assertEqual(second.status, "requesting_approval")
        self.assertEqual(runtime.approval_state(second.task_id), "queued")

        self.assertEqual(runtime.cancel_queued(), 1)
        self.assertEqual(second.status, "cancelled")
        self.assertEqual(runtime.approval_state(second.task_id), "none")
        self.assertEqual(runtime.approval_state(first.task_id), "active")
        self.assertFalse(first.future.done())
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertIs(submitted.get("ticket"), second)
        with self.assertRaises(PermissionError):
            second.future.result(timeout=1)
        self.assertTrue(permissions.resolve_request(
            self.shown[-1][0], "once"
        ))
        self.assertEqual(first.future.result(timeout=2), "done")
        self.assertEqual(calls, ["visible"])

    def test_cancel_queued_leaves_visible_approval_untouched(self):
        calls = []
        runtime, first, first_request = self._runtime_and_ticket(calls)
        second = runtime.submit(
            "friday", "edith", {"task": "bulk-queued-cancel"},
            title="Queued task", detail="This one should be cancelled."
        )
        self.assertEqual(runtime.approval_state(first.task_id), "active")
        self.assertEqual(runtime.approval_state(second.task_id), "queued")
        self.assertEqual(runtime.cancel_queued(), 1)
        self.assertEqual(runtime.approval_state(first.task_id), "active")
        self.assertEqual(runtime.approval_state(second.task_id), "none")
        self.assertEqual(first.status, "awaiting_approval")
        self.assertEqual(second.status, "cancelled")
        self.assertFalse(first.future.done())
        with self.assertRaises(PermissionError):
            second.future.result(timeout=1)
        self.assertEqual(runtime.cancel_queued(), 0)
        self.assertTrue(permissions.resolve_request(first_request, "once"))
        self.assertEqual(first.future.result(timeout=2), "done")
        self.assertEqual(calls, ["race-safe"])

    def test_cancel_queued_is_scoped_to_the_owning_runtime(self):
        calls = []
        runtime_a, first, _first_request = self._runtime_and_ticket(calls)
        second = runtime_a.submit(
            "friday", "edith", {"task": "runtime-a-queued"},
            title="Runtime A queued task", detail="Only runtime A may cancel this."
        )
        hub_b = AgentHub()
        hub_b.register("vision", lambda envelope: calls.append(envelope.payload["task"]) or "done")
        runtime_b = AgentTaskRuntime(hub_b, max_workers=1, max_outstanding=2)
        self.addCleanup(runtime_b.close)
        third = runtime_b.submit(
            "ultron", "vision", {"task": "runtime-b-queued"},
            title="Runtime B queued task", detail="Runtime A must not cancel this."
        )
        self.assertEqual(runtime_a.approval_state(first.task_id), "active")
        self.assertEqual(runtime_a.approval_state(second.task_id), "queued")
        self.assertEqual(runtime_b.approval_state(third.task_id), "queued")
        self.assertEqual(runtime_a.cancel_queued(), 1)
        self.assertEqual(runtime_a.approval_state(first.task_id), "active")
        self.assertEqual(runtime_a.approval_state(second.task_id), "none")
        self.assertEqual(runtime_b.approval_state(third.task_id), "queued")
        self.assertFalse(third.future.done())

    def test_cancel_queued_does_not_cancel_a_request_promoted_during_the_batch(self):
        calls = []
        runtime, first, first_request = self._runtime_and_ticket(calls)
        second = runtime.submit(
            "friday", "edith", {"task": "promotion-race"},
            title="Promoted task", detail="Must remain visible."
        )
        original_cancel = runtime.cancel
        def promote_before_queued_cancel(task_id, *, queued_only=False):
            permissions.resolve_request(first_request, "once")
            return original_cancel(task_id, queued_only=queued_only)
        runtime.cancel = promote_before_queued_cancel
        self.assertEqual(runtime.cancel_queued(), 0)
        self.assertEqual(runtime.approval_state(second.task_id), "active")
        self.assertFalse(second.future.done())
        runtime.cancel = original_cancel
        self.assertTrue(runtime.cancel(second.task_id))
        self.assertEqual(second.status, "cancelled")
        self.assertEqual(first.future.result(timeout=2), "done")

    def test_runtime_close_revokes_visible_and_queued_approval_requests(self):
        calls = []
        runtime, first, first_request = self._runtime_and_ticket(calls)
        second = runtime.submit(
            "friday", "edith", {"task": "also-cancel"},
            title="Second share", detail="Must be cancelled on shutdown."
        )
        second_request = next(
            request_id for request_id in permissions._pending
            if request_id != first_request
        )
        self.assertEqual(len(self.shown), 1)
        self.assertEqual(first.status, "awaiting_approval")
        self.assertEqual(second.status, "awaiting_approval")

        runtime.close(wait=True)

        self.assertEqual(first.status, "cancelled")
        self.assertEqual(second.status, "cancelled")
        with self.assertRaises(PermissionError):
            first.future.result(timeout=1)
        with self.assertRaises(PermissionError):
            second.future.result(timeout=1)
        self.assertEqual(permissions._pending, {})
        self.assertEqual(permissions.pending_request_id(), "")
        self.assertEqual(runtime._permission_requests, {})
        self.assertEqual(calls, [])

    def test_shutdown_during_submit_does_not_restore_awaiting_status(self):
        hub = AgentHub()
        hub.register("edith", lambda _envelope: "must-not-run")
        original_transfer = hub.transfer
        transfer_returned = threading.Event()
        release_submit = threading.Event()

        def blocked_transfer(*args, **kwargs):
            status = original_transfer(*args, **kwargs)
            transfer_returned.set()
            release_submit.wait(2)
            return status

        hub.transfer = blocked_transfer
        runtime = AgentTaskRuntime(hub, max_workers=1, max_outstanding=2)
        self.addCleanup(runtime.close)
        submitted = []

        worker = threading.Thread(target=lambda: submitted.append(runtime.submit(
            "jarvis", "edith", {"task": "shutdown-race"},
            title="Shutdown race", detail="Runtime closes before submit returns."
        )))
        worker.start()
        self.assertTrue(transfer_returned.wait(1))
        ticket = next(iter(runtime._tickets.values()))
        self.assertEqual(ticket.status, "requesting_approval")

        runtime.close(wait=True)
        release_submit.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(submitted), 1)
        self.assertEqual(ticket.status, "cancelled")
        with self.assertRaises(PermissionError):
            ticket.future.result(timeout=1)
        self.assertEqual(permissions._pending, {})
        self.assertEqual(runtime._permission_requests, {})

    def test_duplicate_revoke_only_resolves_once(self):
        calls = []
        runtime, ticket, _request_id = self._runtime_and_ticket(calls)
        self.assertTrue(runtime.cancel(ticket.task_id))
        self.assertFalse(runtime.cancel(ticket.task_id))
        self.assertEqual(ticket.status, "cancelled")
        self.assertEqual(calls, [])

    def test_failed_cancel_resolution_does_not_leave_cancel_intent(self):
        calls = []
        runtime, ticket, request_id = self._runtime_and_ticket(calls)
        with patch("core.agent_runtime.permissions.resolve_request", return_value=False):
            self.assertFalse(runtime.cancel(ticket.task_id))
        self.assertNotIn(ticket.task_id, runtime._cancel_requested)
        self.assertEqual(ticket.status, "awaiting_approval")
        self.assertTrue(permissions.resolve_request(request_id, "once"))
        self.assertEqual(ticket.future.result(timeout=2), "done")
        self.assertEqual(calls, ["race-safe"])
        self.assertNotIn(ticket.task_id, runtime._permission_requests)


if __name__ == "__main__":
    unittest.main()
