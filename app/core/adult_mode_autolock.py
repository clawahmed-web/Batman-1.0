"""When the mode locks itself, and the one thing it must never do on its own.

The mode is meant to be open only while the person is using it. Two rules come out of that,
and they pull in opposite directions if they are not written down:

* it locks when it is left: the window closes, the app goes to the background, or the person
  stops touching it for a while;
* it never opens by itself. Not at start-up, not when the assistant is switched, not when an
  avatar is chosen, not when a model changes. Coming back needs the person, every time.

This module is the policy only. It decides whether to lock and why, and the caller does the
locking through ``core.adult_mode``; nothing here unlocks anything, because there is no path
in it that could.
"""
from __future__ import annotations

import time

#: How long the person can be away from a background window before it has to be asked again.
GRACE_SECONDS = 30
#: How long without a sign of life before the mode locks itself.
IDLE_SECONDS = 300


class AutoLockError(RuntimeError):
    """The policy cannot be applied as asked."""


def _check(seconds: int, name: str) -> int:
    if not isinstance(seconds, int) or isinstance(seconds, bool) or seconds < 0:
        raise AutoLockError(f"{name} is a whole number of seconds, zero or more")
    return seconds


class AutoLock:
    """What has happened to the window, and what that means for the lock."""

    def __init__(self, *, idle_seconds: int = IDLE_SECONDS,
                 grace_seconds: int = GRACE_SECONDS):
        self.idle_seconds = _check(idle_seconds, "the idle time")
        self.grace_seconds = _check(grace_seconds, "the grace time")
        self.last_seen = time.monotonic()
        self.away_since: float | None = None
        self.locked = False

    # --- the person was here ---------------------------------------------

    def seen(self) -> None:
        """A sign of life: the clock that leads to an idle lock starts again."""
        self.last_seen = time.monotonic()

    def opened(self) -> None:
        """The mode was just unlocked by the person, so the idle clock starts now."""
        self.locked = False
        self.away_since = None
        self.seen()

    # --- events -----------------------------------------------------------

    def on_close(self) -> dict:
        """The window is closing: lock, and say so plainly."""
        self.locked = True
        return {"lock": True, "why": "the window is closing"}

    def on_background(self) -> dict:
        """The app went to the background: lock now, and remember when."""
        self.away_since = time.monotonic()
        self.locked = True
        return {"lock": True, "why": "the app went to the background"}

    def on_resume(self) -> dict:
        """The app came back: it does not open itself, and a short absence is not a pass."""
        away = None if self.away_since is None else time.monotonic() - self.away_since
        self.away_since = None
        self.seen()
        if self.locked:
            return {"lock": True, "why": "it was locked while the app was in the background",
                    "away_seconds": away, "needs_password": True}
        if away is not None and away >= self.grace_seconds:
            self.locked = True
            return {"lock": True, "why": "the app was away longer than the grace period",
                    "away_seconds": away, "needs_password": True}
        return {"lock": False, "why": "back within the grace period", "away_seconds": away,
                "needs_password": False}

    def tick(self, *, now: float | None = None) -> dict:
        """A regular check: has it been idle long enough to lock?"""
        now = time.monotonic() if now is None else float(now)
        idle = now - self.last_seen
        if idle >= self.idle_seconds and not self.locked:
            self.locked = True
            return {"lock": True, "why": f"nothing happened for {int(idle)} seconds",
                    "idle_seconds": int(idle)}
        return {"lock": False, "why": "in use", "idle_seconds": int(idle)}

    # --- the one thing it never does -------------------------------------

    def on_startup(self) -> dict:
        """Starting the app is not a reason to be in this mode."""
        return {"open": False, "why": "starting the app never opens the mode"}

    def on_assistant_switch(self) -> dict:
        return {"open": False, "why": "switching assistant never opens the mode"}

    def on_avatar_chosen(self) -> dict:
        return {"open": False, "why": "choosing an avatar never opens the mode"}

    def on_model_changed(self) -> dict:
        return {"open": False, "why": "changing the model never opens the mode"}
