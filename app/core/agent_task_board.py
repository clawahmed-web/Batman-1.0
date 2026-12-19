"""Presentation-safe task history for the desktop assistant delegation panel.

The board owns only task tickets returned by AgentTaskRuntime. It never grants
permissions; every submission still passes through AgentHub/P030.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TaskSnapshot:
    task_id: str
    recipient: str
    status: str
    result: str = ""


class AgentTaskBoard:
    def __init__(self, runtime: Any, sender_profile_id: str) -> None:
        if runtime is None or not callable(getattr(runtime, "submit", None)):
            raise ValueError("A configured AgentTaskRuntime is required")
        if not isinstance(sender_profile_id, str) or not sender_profile_id.strip():
            raise ValueError("A sender profile ID is required")
        self._runtime = runtime
        self._sender = sender_profile_id.strip()
        self._tickets: dict[str, tuple[str, Any]] = {}
        self._lock = threading.RLock()

    def submit(self, recipient: str, task: str):
        if not isinstance(recipient, str) or not recipient.strip():
            raise ValueError("Choose a recipient assistant")
        if not isinstance(task, str) or not task.strip() or len(task) > 8000:
            raise ValueError("Task must contain 1–8000 characters")
        ticket = self._runtime.submit(
            self._sender, recipient.strip(), {"task": task.strip()},
            title="Delegated assistant task",
            detail=f"Send this task to {recipient.strip()} for a text response.",
        )
        with self._lock:
            self._tickets[ticket.task_id] = (recipient.strip(), ticket)
            while len(self._tickets) > 100:
                oldest = next(iter(self._tickets))
                self._tickets.pop(oldest, None)
        return ticket

    def snapshots(self) -> tuple[TaskSnapshot, ...]:
        with self._lock:
            rows = tuple(self._tickets.items())
        result = []
        for task_id, (recipient, ticket) in rows:
            text = ""
            if ticket.future.done():
                try:
                    text = str(ticket.future.result())
                except Exception as exc:
                    text = f"{type(exc).__name__}: {exc}"
            result.append(TaskSnapshot(
                task_id=task_id, recipient=recipient,
                status=str(ticket.status), result=text[:12000],
            ))
        return tuple(result)
