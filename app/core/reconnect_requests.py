"""Thread-safe coalescing for concurrent session reconnect requests."""
from __future__ import annotations

import threading


class ReconnectRequestState:
    """Merge requests until the session loop atomically consumes one batch.

    A fresh-session request (keep_context=False) always wins over ordinary
    resumable reconnects in the same batch. This prevents a later device or
    network event from accidentally undoing a deliberate voice-change reset.
    """

    def __init__(self, max_reasons: int = 4):
        self._lock = threading.Lock()
        self._max_reasons = max(1, int(max_reasons))
        self._pending = False
        self._keep_context = True
        self._reasons: list[str] = []
        self._more_reasons = False

    def request(self, keep_context: bool = True, reason: str = "") -> None:
        label = str(reason or "").strip()
        with self._lock:
            if not self._pending:
                self._pending = True
                self._keep_context = bool(keep_context)
                self._reasons = []
                self._more_reasons = False
            else:
                self._keep_context = self._keep_context and bool(keep_context)
            if label and label not in self._reasons:
                if len(self._reasons) < self._max_reasons:
                    self._reasons.append(label)
                else:
                    self._more_reasons = True

    def consume(self) -> dict | None:
        """Atomically return and clear the current batch, or None if empty."""
        with self._lock:
            if not self._pending:
                return None
            reasons = list(self._reasons)
            if self._more_reasons:
                reasons.append("additional reconnect causes")
            result = {
                "keep_context": self._keep_context,
                "reason": " + ".join(reasons) if reasons else "settings",
            }
            self._pending = False
            self._keep_context = True
            self._reasons = []
            self._more_reasons = False
            return result

    @property
    def pending(self) -> bool:
        with self._lock:
            return self._pending

