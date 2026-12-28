"""Deterministic bounded exponential backoff for reconnect attempts."""
from __future__ import annotations


class ReconnectBackoff:
    """Track consecutive connection failures without retaining stale delays.

    The first network failure advances from the initial delay to 6 seconds,
    preserving the existing 3 -> 6 -> 12 ... progression. A successful session
    resets the streak. Explicit transitions can set a delay without recording a
    network failure.
    """

    def __init__(self, base_delay: float = 3, max_delay: float = 60,
                 multiplier: float = 2):
        base = float(base_delay)
        maximum = float(max_delay)
        factor = float(multiplier)
        if base < 0:
            raise ValueError("base_delay must be non-negative")
        if maximum < base:
            raise ValueError("max_delay must be at least base_delay")
        if factor <= 1:
            raise ValueError("multiplier must be greater than one")
        self.base_delay = base
        self.max_delay = maximum
        self.multiplier = factor
        self._current = base

    @property
    def current(self) -> float:
        return self._current

    def failure(self) -> float:
        """Advance one consecutive network failure and return its retry delay."""
        self._current = min(
            max(self.base_delay, self._current) * self.multiplier,
            self.max_delay,
        )
        return self._current

    def reset(self) -> float:
        """Clear the failure streak after a stable session or recovery path."""
        self._current = self.base_delay
        return self._current

    def reset_if_stable(self, connected_for: float,
                        stable_after: float = 30) -> bool:
        """Reset only when the session remained connected for the stability window."""
        duration = float(connected_for)
        threshold = float(stable_after)
        if duration < 0 or threshold < 0:
            raise ValueError("durations must be non-negative")
        if duration < threshold:
            return False
        self.reset()
        return True

    def set_delay(self, seconds: float) -> float:
        """Set an explicit delay for a deliberate model/API transition."""
        value = float(seconds)
        if value < 0:
            raise ValueError("delay must be non-negative")
        self._current = min(value, self.max_delay)
        return self._current
