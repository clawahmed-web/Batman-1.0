"""Bounded concurrent task execution for explicitly registered assistant handlers.

Consent is still owned by AgentHub/P030. This scheduler controls execution
capacity and task state; it does not approve, persist, or silently dispatch work.
"""
from __future__ import annotations

import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

from core.agent_hub import AgentEnvelope, AgentHub, hub as default_hub
from core import permissions


@dataclass
class TaskTicket:
    task_id: str
    status: str
    future: Future = field(default_factory=Future)


class AgentTaskRuntime:
    def __init__(self, agent_hub: AgentHub | None = None, *,
                 max_workers: int = 4, max_outstanding: int = 32) -> None:
        if type(max_workers) is not int or not 1 <= max_workers <= 16:
            raise ValueError("max_workers must be between 1 and 16")
        if type(max_outstanding) is not int or not max_workers <= max_outstanding <= 256:
            raise ValueError("max_outstanding must be between max_workers and 256")
        self.hub = agent_hub or default_hub
        self._executor = ThreadPoolExecutor(max_workers=max_workers,
                                            thread_name_prefix="batman-agent")
        self._max_outstanding = max_outstanding
        self._lock = threading.RLock()
        self._tickets: dict[str, TaskTicket] = {}
        self._permission_requests: dict[str, str] = {}
        self._cancel_requested: set[str] = set()
        self._closed = False

    def register(self, profile_id: str,
                 handler: Callable[[AgentEnvelope], str | None]) -> None:
        if not callable(handler):
            raise ValueError("Assistant handler must be callable")

        def bounded(envelope: AgentEnvelope) -> str | None:
            # AgentHub invokes this only after P030 consent. The executor bounds
            # simultaneous model/task work independently of approval threads.
            return self._executor.submit(handler, envelope).result()

        self.hub.register(profile_id, bounded)

    def submit(self, sender: str, recipient: str, payload: dict, *,
               title: str, detail: str) -> TaskTicket:
        with self._lock:
            if self._closed:
                raise RuntimeError("Agent task runtime is closed")
            active = sum(not ticket.future.done() for ticket in self._tickets.values())
            if active >= self._max_outstanding:
                raise RuntimeError("Agent task queue is full")
            task_id = uuid.uuid4().hex
            ticket = TaskTicket(task_id=task_id, status="requesting_approval")
            self._tickets[task_id] = ticket

        def completed(result: str) -> None:
            with self._lock:
                ticket.status = "completed" if not str(result).startswith("It failed:") else "failed"
                self._permission_requests.pop(task_id, None)
            if not ticket.future.done():
                ticket.future.set_result(str(result))

        def requested(request_id: str) -> None:
            with self._lock:
                cancel_now = self._closed or ticket.future.done()
                if not cancel_now:
                    self._permission_requests[task_id] = request_id
            # The consent request is not yet displayable while this callback
            # runs. If shutdown won the race, deny it before the banner appears.
            if cancel_now:
                with self._lock:
                    self._cancel_requested.add(task_id)
                if not permissions.resolve_request(request_id, "deny"):
                    with self._lock:
                        self._cancel_requested.discard(task_id)

        def cancelled() -> None:
            with self._lock:
                ticket.status = "cancelled" if task_id in self._cancel_requested else "denied"
                self._permission_requests.pop(task_id, None)
                self._cancel_requested.discard(task_id)
            if not ticket.future.done():
                ticket.future.set_exception(PermissionError("Assistant task was not approved"))

        try:
            status = self.hub.transfer(
                sender, recipient, "task", payload,
                title, detail, report=completed, on_cancel=cancelled,
                on_request=requested,
            )
            with self._lock:
                if not ticket.future.done() and not self._closed:
                    ticket.status = {
                        "approval_pending": "awaiting_approval",
                        "allowed_by_grant": "running",
                        "allowed_same_assistant": "running",
                    }.get(status, ticket.status)
            if status not in {"approval_pending", "allowed_by_grant", "allowed_same_assistant"}:
                if not ticket.future.done():
                    ticket.future.set_exception(PermissionError(f"Task transfer blocked: {status}"))
                with self._lock:
                    ticket.status = "denied"
        except Exception:
            with self._lock:
                ticket.status = "failed"
            if not ticket.future.done():
                ticket.future.set_exception(RuntimeError("Task could not be submitted"))
            raise
        return ticket

    def get(self, task_id: str) -> TaskTicket | None:
        with self._lock:
            return self._tickets.get(task_id)

    def approval_state(self, task_id: str) -> str:
        """Return active/queued/none for a task's ephemeral consent request."""
        with self._lock:
            ticket = self._tickets.get(task_id)
            request_id = self._permission_requests.get(task_id)
            if (ticket is None or ticket.future.done() or not request_id
                    or ticket.status not in {"requesting_approval", "awaiting_approval"}):
                return "none"
        return permissions.request_state(request_id)

    def cancel(self, task_id: str, *, queued_only: bool = False) -> bool:
        """Cancel a pending approval; optionally require it to still be queued.

        A queued-only cancellation is rechecked atomically by the permission
        resolver so promotion to the visible prompt cannot be withdrawn by it.
        Approved/running work is never forcibly interrupted.
        """
        with self._lock:
            ticket = self._tickets.get(task_id)
            request_id = self._permission_requests.get(task_id)
            if (ticket is None or ticket.status != "awaiting_approval"
                    or not request_id or ticket.future.done()):
                return False
            self._cancel_requested.add(task_id)
        if queued_only:
            resolved = permissions.resolve_request(
                request_id, "deny", queued_only=True
            )
        else:
            # Preserve the original two-argument call contract for existing
            # integrations and tests that wrap the permission resolver.
            resolved = permissions.resolve_request(request_id, "deny")
        if not resolved:
            state = permissions.request_state(request_id)
            with self._lock:
                self._cancel_requested.discard(task_id)
                if state == "none":
                    self._permission_requests.pop(task_id, None)
            return False
        return True

    def cancel_queued(self) -> int:
        """Cancel every still-queued approval owned by this runtime only."""
        with self._lock:
            candidates = [
                task_id for task_id, ticket in self._tickets.items()
                if (ticket.status == "awaiting_approval" and not ticket.future.done()
                    and self._permission_requests.get(task_id))
            ]
        cancelled = 0
        for task_id in candidates:
            if self.cancel(task_id, queued_only=True):
                cancelled += 1
        return cancelled

    def close(self, *, wait: bool = True) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            pending = []
            for task_id, ticket in self._tickets.items():
                if ticket.future.done():
                    continue
                request_id = self._permission_requests.get(task_id)
                if request_id:
                    self._cancel_requested.add(task_id)
                    pending.append((task_id, request_id, ticket))
                else:
                    # No consent request was registered yet. The requested()
                    # callback will observe _closed and deny it if it arrives.
                    ticket.status = "cancelled"
                    ticket.future.set_exception(
                        RuntimeError("Agent task runtime closed before execution"))
        for task_id, request_id, ticket in pending:
            resolved = permissions.resolve_request(request_id, "deny")
            if not resolved:
                # Approval may have won the race. Do not pretend running work
                # was cancelled; let its completion callback settle the ticket.
                with self._lock:
                    self._cancel_requested.discard(task_id)
                    if not ticket.future.done() and ticket.status == "awaiting_approval":
                        ticket.status = "running"
        self._executor.shutdown(wait=wait, cancel_futures=True)


