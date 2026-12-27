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

    def test_cancel_queued_delegates_to_runtime_and_returns_count(self):
        class QueueRuntime(FakeRuntime):
            def cancel_queued(self):
                return 3
        board = AgentTaskBoard(QueueRuntime(), "jarvis")
        self.assertEqual(board.cancel_queued(), 3)
        class LegacyRuntime(FakeRuntime):
            pass
        self.assertEqual(AgentTaskBoard(LegacyRuntime(), "jarvis").cancel_queued(), 0)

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

    def test_cleanup_stale_is_a_compatibility_noop_and_preserves_task(self):
        self.board.submit("edith", "Do work")
        self.runtime.ticket.status = "completed"
        self.runtime.ticket.future.set_result("Finished")
        recipient, ticket, task, _created = self.board._tickets["task-001"]
        self.board._tickets["task-001"] = (recipient, ticket, task, 0.0)
        self.assertEqual(self.board.cleanup_stale(max_age_seconds=1), 0)
        self.assertEqual(len(self.board.snapshots()), 1)
        self.assertEqual(self.board.snapshots()[0].task_id, "task-001")

    def test_batch_id_is_shared_by_fanout_tickets_and_persisted_as_metadata(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class BatchRuntime:
            def __init__(self):
                self.calls = []
            def submit(self, sender, recipient, payload, *, title, detail):
                self.calls.append(recipient)
                return SimpleNamespace(
                    task_id=f"batch-task-{len(self.calls)}",
                    status="awaiting_approval",
                    future=Future(),
                )

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            board = AgentTaskBoard(BatchRuntime(), "jarvis", store)
            private_prompt = "PRIVATE_BATCH_PROMPT_9f13"
            private_output = "PRIVATE_BATCH_OUTPUT_4c82"
            first = board.submit("edith", private_prompt, batch_id="batch-123")
            first.future.set_result(private_output)
            board.submit("friday", "Analyze the second angle", batch_id="batch-123")
            snapshots = board.snapshots()
            self.assertEqual({row.batch_id for row in snapshots}, {"batch-123"})
            records = store.list_records(query="batch-123")
            self.assertEqual({row.task_id for row in records}, {"batch-task-1", "batch-task-2"})
            self.assertTrue(all(row.batch_id == "batch-123" for row in records))
            persisted = (Path(tmp) / "history.sqlite3").read_bytes()
            self.assertNotIn(private_prompt.encode(), persisted)
            self.assertNotIn(private_output.encode(), persisted)
            reopened_store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            reopened_board = AgentTaskBoard(BatchRuntime(), "jarvis", reopened_store)
            recovered = reopened_board.snapshots()
            self.assertEqual({row.batch_id for row in recovered}, {"batch-123"})
            self.assertTrue(all(row.status == "interrupted" for row in recovered))

    def test_retry_preserves_original_batch_identity(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class RetryRuntime:
            def __init__(self):
                self.tickets = []
            def submit(self, sender, recipient, payload, *, title, detail):
                future = Future()
                ticket = SimpleNamespace(
                    task_id=f"retry-{len(self.tickets) + 1}",
                    status="awaiting_approval",
                    future=future,
                )
                self.tickets.append(ticket)
                return ticket

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            runtime = RetryRuntime()
            board = AgentTaskBoard(runtime, "jarvis", store)
            original = board.submit("edith", "Analyze this", batch_id="batch-retry")
            original.status = "failed"
            original.future.set_result("temporary failure")
            retried = board.retry(original.task_id)
            self.assertEqual(retried.task_id, "retry-2")
            rows = store.list_records(query="batch-retry")
            self.assertEqual({row.task_id for row in rows}, {"retry-1", "retry-2"})
            self.assertTrue(all(row.batch_id == "batch-retry" for row in rows))

    def test_resubmit_interrupted_preserves_batch_identity_with_fresh_ticket(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class ResubmitRuntime:
            def submit(self, sender, recipient, payload, *, title, detail):
                return SimpleNamespace(
                    task_id="replacement-task",
                    status="awaiting_approval",
                    future=Future(),
                )

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            store.record(
                "interrupted-task", "jarvis", "edith", "interrupted",
                batch_id="batch-recovery",
            )
            board = AgentTaskBoard(ResubmitRuntime(), "jarvis", store)
            ticket = board.resubmit_interrupted("interrupted-task", "User supplied replacement text")
            self.assertEqual(ticket.task_id, "replacement-task")
            self.assertEqual(store.get_record("interrupted-task").status, "resubmitted")
            self.assertEqual(store.get_record("replacement-task").batch_id, "batch-recovery")

    def test_batch_id_validation_is_bounded(self):
        with self.assertRaises(ValueError):
            self.board.submit("edith", "Do work", batch_id=" ")
        with self.assertRaises(ValueError):
            self.board.submit("edith", "Do work", batch_id="x" * 129)
        self.assertEqual(self.runtime.calls, [])

    def test_snapshot_exposes_ephemeral_approval_state_only(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class ApprovalRuntime:
            def __init__(self):
                self.states = {}
                self.ticket = None
            def submit(self, sender, recipient, payload, *, title, detail):
                self.ticket = SimpleNamespace(
                    task_id="approval-state-task",
                    status="awaiting_approval",
                    future=Future(),
                )
                return self.ticket
            def approval_state(self, task_id):
                return self.states.get(task_id, "")

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            runtime = ApprovalRuntime()
            board = AgentTaskBoard(runtime, "jarvis", store)
            board.submit("edith", "Show the active consent state")
            runtime.states["approval-state-task"] = "active"
            self.assertEqual(board.snapshots()[0].approval_state, "active")
            runtime.states["approval-state-task"] = "queued"
            self.assertEqual(board.snapshots()[0].approval_state, "queued")

            recovered = AgentTaskBoard(ApprovalRuntime(), "jarvis", store)
            self.assertEqual(recovered.snapshots()[0].approval_state, "")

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

    def test_share_result_creates_new_consent_request_and_persists_metadata_only(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class ShareRuntime:
            def __init__(self):
                self.tickets = []
            def submit(self, sender, recipient, payload, *, title, detail):
                future = Future()
                ticket = SimpleNamespace(
                    task_id=f"share-task-{len(self.tickets) + 1}",
                    status="awaiting_approval",
                    future=future,
                )
                self.tickets.append((sender, recipient, payload, title, detail, ticket))
                return ticket

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.sqlite3"
            store = TaskHistoryStore(path)
            runtime = ShareRuntime()
            board = AgentTaskBoard(runtime, "jarvis", store)
            original = board.submit("edith", "private task", batch_id="batch-share")
            original.status = "completed"
            original.future.set_result("PRIVATE_RESULT_CONTENT_8f12")
            with self.assertRaises(PermissionError):
                board.share_result(original.task_id, "friday")
            shared = board.share_result(original.task_id, "friday", confirmed=True)
            self.assertEqual(shared.status, "awaiting_approval")
            self.assertEqual(len(runtime.tickets), 2)
            sender, recipient, payload, _title, _detail, _ticket = runtime.tickets[1]
            self.assertEqual((sender, recipient), ("jarvis", "friday"))
            self.assertIn("PRIVATE_RESULT_CONTENT_8f12", payload["task"])
            self.assertIn("untrusted reference context", payload["task"])
            events = store.list_result_shares(sender_profile="jarvis")
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["source_task_id"], original.task_id)
            self.assertEqual(events[0]["share_task_id"], shared.task_id)
            self.assertEqual(events[0]["recipient_profile"], "friday")
            shared_snapshot = next(row for row in board.snapshots() if row.task_id == shared.task_id)
            self.assertEqual((shared_snapshot.recipient, shared_snapshot.status), ("friday", "awaiting_approval"))
            self.assertEqual(store.get_record(shared.task_id).batch_id, "batch-share")
            raw = path.read_bytes()
            self.assertNotIn(b"PRIVATE_RESULT_CONTENT_8f12", raw)
            board.result_share_events()
            self.assertEqual(store.list_result_shares(sender_profile="jarvis")[0]["status"], "awaiting_approval")

    def test_share_can_be_revoked_only_before_recipient_approval(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class RevocableRuntime:
            def __init__(self):
                self.tickets = []
                self.cancelled = []
            def submit(self, sender, recipient, payload, *, title, detail):
                ticket = SimpleNamespace(
                    task_id=f"revocable-{len(self.tickets) + 1}",
                    status="awaiting_approval", future=Future(),
                )
                self.tickets.append(ticket)
                return ticket
            def cancel(self, task_id):
                self.cancelled.append(task_id)
                ticket = next(row for row in self.tickets if row.task_id == task_id)
                if ticket.future.done() or ticket.status != "awaiting_approval":
                    return False
                ticket.status = "cancelled"
                ticket.future.set_exception(RuntimeError("cancelled"))
                return True

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            runtime = RevocableRuntime()
            board = AgentTaskBoard(runtime, "jarvis", store)
            source = board.submit("edith", "private task")
            source.status = "completed"
            source.future.set_result("shareable result")
            shared = board.share_result(source.task_id, "friday", confirmed=True)
            share_id = store.list_result_shares(sender_profile="jarvis")[0]["share_id"]
            with self.assertRaises(PermissionError):
                board.revoke_result_share(share_id)
            self.assertTrue(board.revoke_result_share(share_id, confirmed=True))
            self.assertEqual(runtime.cancelled, [shared.task_id])
            self.assertEqual(store.get_record(shared.task_id).status, "cancelled")
            self.assertEqual(store.list_result_shares(sender_profile="jarvis")[0]["status"], "revoked")
            with self.assertRaises(KeyError):
                board.revoke_result_share(share_id, confirmed=True)

    def test_share_revoke_is_blocked_after_recipient_approval_or_execution(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class Runtime:
            def submit(self, sender, recipient, payload, *, title, detail):
                return SimpleNamespace(task_id="share-live", status="running", future=Future())
            def cancel(self, task_id):
                raise AssertionError("running shares must never be cancelled by revoke")

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            board = AgentTaskBoard(Runtime(), "jarvis", store)
            source = board.submit("edith", "task")
            source.status = "completed"
            source.future.set_result("result")
            board.share_result(source.task_id, "friday", confirmed=True)
            share_id = store.list_result_shares(sender_profile="jarvis")[0]["share_id"]
            with self.assertRaises(ValueError):
                board.revoke_result_share(share_id, confirmed=True)

    def test_share_result_rejects_pending_task_and_self_recipient(self):
        import tempfile
        from pathlib import Path
        from core.task_history_store import TaskHistoryStore

        class ShareRuntime:
            def submit(self, sender, recipient, payload, *, title, detail):
                return SimpleNamespace(task_id="share-1", status="awaiting_approval", future=Future())

        with tempfile.TemporaryDirectory() as tmp:
            store = TaskHistoryStore(Path(tmp) / "history.sqlite3")
            board = AgentTaskBoard(ShareRuntime(), "jarvis", store)
            pending = board.submit("edith", "private task")
            with self.assertRaises(ValueError):
                board.share_result(pending.task_id, "friday", confirmed=True)
            pending.status = "completed"
            pending.future.set_result("result")
            with self.assertRaises(ValueError):
                board.share_result(pending.task_id, "jarvis", confirmed=True)


if __name__ == "__main__":
    unittest.main()
