"""Detect a stalled live microphone callback stream without mistaking silence for failure.

The sounddevice callback runs even when the room is quiet or audio is gated by
mute, wake-word, push-to-talk or input-lock. Liveness is therefore based only
on callback arrival, never on signal amplitude or transcript activity.
"""
from __future__ import annotations

import threading
import time


class AudioLivenessWatchdog:
    """Thread-safe callback heartbeat with a stale grace period and debounce."""

    def __init__(self, stale_after: float = 8.0, confirmations: int = 2):
        self.stale_after = max(1.0, float(stale_after))
        self.confirmations = max(1, int(confirmations))
        self._lock = threading.Lock()
        self._active = False
        self._last_callback = None
        self._stale_count = 0
        self._stalled = False

    def set_stream_active(self, active: bool, now: float | None = None) -> None:
        now = time.monotonic() if now is None else float(now)
        with self._lock:
            self._active = bool(active)
            self._last_callback = now if active else None
            self._stale_count = 0
            self._stalled = False

    def record_callback(self, now: float | None = None) -> None:
        stamp = time.monotonic() if now is None else float(now)
        with self._lock:
            if not self._active:
                return
            self._last_callback = stamp
            self._stale_count = 0
            self._stalled = False

    def observe(self, now: float | None = None) -> bool:
        """Return True once per confirmed stall; callbacks automatically re-arm it."""
        stamp = time.monotonic() if now is None else float(now)
        with self._lock:
            if not self._active:
                self._stale_count = 0
                return False
            if self._last_callback is None:
                self._last_callback = stamp
                return False
            if stamp - self._last_callback < self.stale_after:
                self._stale_count = 0
                return False
            self._stale_count += 1
            if self._stale_count < self.confirmations or self._stalled:
                return False
            self._stalled = True
            return True

    def snapshot(self, now: float | None = None) -> dict:
        stamp = time.monotonic() if now is None else float(now)
        with self._lock:
            age = (None if self._last_callback is None
                   else max(0.0, stamp - self._last_callback))
            return {
                "active": self._active,
                "last_callback_age_s": age,
                "stale_count": self._stale_count,
                "stalled": self._stalled,
            }
