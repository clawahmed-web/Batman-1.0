"""Thread-safe runtime counters for the live microphone and speaker streams.

These counters describe stream activity and PortAudio callback flags. They do
not claim that the microphone contains intelligible speech or that a speaker
is physically audible; the Audio Devices panel's TEST controls remain the
human-verifiable signal checks.
"""
from __future__ import annotations

import threading
import time


class AudioHealthMonitor:
    def __init__(self):
        self._lock = threading.Lock()
        self._input_callbacks = 0
        self._input_frames = 0
        self._input_overflows = 0
        self._input_underflows = 0
        self._output_writes = 0
        self._output_bytes = 0
        self._output_errors = 0
        self._reconnects = 0
        self._fallbacks = 0
        self._last_input = None
        self._last_output = None
        self._last_error = ""
        self._last_reconnect_reason = ""

    @staticmethod
    def _flag(status, name):
        try:
            return bool(getattr(status, name, False))
        except Exception:
            return False

    def record_input(self, frames: int, status=None) -> None:
        now = time.monotonic()
        with self._lock:
            self._input_callbacks += 1
            self._input_frames += max(0, int(frames or 0))
            self._last_input = now
            if self._flag(status, "input_overflow"):
                self._input_overflows += 1
            if self._flag(status, "input_underflow"):
                self._input_underflows += 1

    def record_output(self, byte_count: int) -> None:
        now = time.monotonic()
        with self._lock:
            self._output_writes += 1
            self._output_bytes += max(0, int(byte_count or 0))
            self._last_output = now

    def record_output_error(self, error) -> None:
        with self._lock:
            self._output_errors += 1
            self._last_error = str(error)[:240]

    def record_reconnect(self, reason: str = "") -> None:
        with self._lock:
            self._reconnects += 1
            self._last_reconnect_reason = str(reason or "unspecified")[:120]

    def record_fallback(self, kind: str, reason: str = "") -> None:
        with self._lock:
            self._fallbacks += 1
            self._last_error = f"{kind} fallback: {reason}"[:240]

    def snapshot(self) -> dict:
        now = time.monotonic()
        with self._lock:
            input_age = (None if self._last_input is None
                         else max(0.0, now - self._last_input))
            output_age = (None if self._last_output is None
                          else max(0.0, now - self._last_output))
            return {
                "input_callbacks": self._input_callbacks,
                "input_frames": self._input_frames,
                "input_overflows": self._input_overflows,
                "input_underflows": self._input_underflows,
                "output_writes": self._output_writes,
                "output_bytes": self._output_bytes,
                "output_errors": self._output_errors,
                "reconnects": self._reconnects,
                "fallbacks": self._fallbacks,
                "input_age_s": input_age,
                "output_age_s": output_age,
                "last_error": self._last_error,
                "last_reconnect_reason": self._last_reconnect_reason,
            }
