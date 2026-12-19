"""In-memory cross-assistant message and task routing.

Every cross-profile transfer is delegated to the human consent gate before the
recipient handler runs. This module does not persist payloads, execute tools,
or grant operating-system permissions.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from typing import Callable

from core import permissions


MAX_PAYLOAD_BYTES = 64 * 1024
_KIND_SCOPE = {
    "message": "conversation_context",
    "task": "tasks",
    "memory": "memory",
    "file": "files",
}


@dataclass(frozen=True)
class AgentEnvelope:
    sender: str
    recipient: str
    kind: str
    payload: dict


class AgentHub:
    """Small explicit router; handlers are registered by trusted app code."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._handlers: dict[str, Callable[[AgentEnvelope], str | None]] = {}

    @staticmethod
    def _known_profile(profile_id: str) -> bool:
        from core.assistant_profiles import initialize_profiles
        return isinstance(profile_id, str) and profile_id in initialize_profiles()

    def register(self, profile_id: str,
                 handler: Callable[[AgentEnvelope], str | None]) -> None:
        if not self._known_profile(profile_id):
            raise ValueError("Unknown assistant profile")
        if not callable(handler):
            raise ValueError("Assistant handler must be callable")
        with self._lock:
            self._handlers[profile_id] = handler

    def unregister(self, profile_id: str) -> bool:
        with self._lock:
            return self._handlers.pop(profile_id, None) is not None

    def registered_profiles(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._handlers))

    @staticmethod
    def _snapshot(payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("Transfer payload must be an object")
        try:
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                 separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError, UnicodeError) as exc:
            raise ValueError("Transfer payload must contain JSON-safe values") from exc
        if len(encoded) > MAX_PAYLOAD_BYTES:
            raise ValueError("Transfer payload exceeds the 64 KiB limit")
        # Round-trip to detach the recipient from caller-owned mutable objects.
        return json.loads(encoded.decode("utf-8"))

    def transfer(self, sender: str, recipient: str, kind: str, payload: dict,
                 title: str, detail: str, report=None, on_cancel=None,
                 on_request=None) -> str:
        """Route one bounded transfer through request_share.

        kind is message/task/memory/file and maps to a distinct consent scope.
        File scope authorizes sharing the supplied data only; it does not grant
        filesystem, device, network, or application access.
        """
        if not self._known_profile(sender) or not self._known_profile(recipient):
            raise ValueError("Unknown assistant profile")
        if kind not in _KIND_SCOPE:
            raise ValueError("Unsupported transfer kind")
        snapshot = self._snapshot(payload)
        with self._lock:
            handler = self._handlers.get(recipient)
        if handler is None:
            if on_cancel:
                on_cancel()
            return "recipient_unavailable"

        scope = _KIND_SCOPE[kind]

        def deliver() -> str:
            # Resolve again at execution time: unregistering while consent is
            # pending must cancel delivery rather than use a stale handler.
            with self._lock:
                current = self._handlers.get(recipient)
            if current is None:
                raise RuntimeError("Recipient assistant is no longer available")
            envelope = AgentEnvelope(sender, recipient, kind, self._snapshot(snapshot))
            result = current(envelope)
            return str(result) if result is not None else "Delivered."

        return permissions.request_share(
            sender_profile_id=sender,
            recipient_profile_id=recipient,
            scope=scope,
            title=title,
            detail=detail,
            run=deliver,
            report=report,
            on_cancel=on_cancel,
            on_request=on_request,
        )


hub = AgentHub()
