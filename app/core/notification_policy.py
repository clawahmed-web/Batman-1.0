"""Notifications: what to send now, what to hold, and until when - never silently dropped.

The matrix asks for priority, quiet hours and channels, and there is no code for any
of it. A notification system without those rules either wakes someone at 3am or
swallows the message; both are worse than being late.

The rules:

* four priorities: ``urgent``, ``high``, ``normal``, ``low``; anything else is refused
  rather than treated as normal;
* quiet hours are a window like ``23:00-07:00``, and it may cross midnight; a window
  that cannot be read is refused, not ignored;
* ``urgent`` is delivered whatever the hour, because a notification that can wait is
  not urgent;
* ``high`` is held during quiet hours unless the user allowed high ones through;
* ``normal`` and ``low`` are held during quiet hours and are told when they will be
  delivered - held, never dropped, and the answer says so;
* channels follow priority: urgent goes everywhere, low stays in the app;
* the decision is a value, so a screen can show it and a test can hold it.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta

URGENT = "urgent"
HIGH = "high"
NORMAL = "normal"
LOW = "low"
PRIORITIES = (URGENT, HIGH, NORMAL, LOW)

IN_APP = "in_app"
DESKTOP = "desktop"
PHONE = "phone"

CHANNELS = {
    URGENT: (IN_APP, DESKTOP, PHONE),
    HIGH: (IN_APP, DESKTOP),
    NORMAL: (IN_APP,),
    LOW: (IN_APP,),
}

DEFAULT_QUIET = "23:00-07:00"


class NotificationPolicyError(RuntimeError):
    """The priority or the quiet window cannot be read."""


def parse_quiet(window: str) -> tuple[time, time]:
    """``23:00-07:00`` -> (23:00, 07:00). Anything else is refused with the text."""
    text = str(window or "").strip()
    if not text:
        raise NotificationPolicyError("the quiet window is empty")
    parts = text.split("-")
    if len(parts) != 2:
        raise NotificationPolicyError(f"the quiet window has to look like 23:00-07:00, not {text!r}")
    try:
        start = time.fromisoformat(parts[0].strip())
        end = time.fromisoformat(parts[1].strip())
    except ValueError as exc:
        raise NotificationPolicyError(f"the quiet window has an unreadable time: {text!r}") from exc
    return start, end


def in_quiet_hours(now: datetime, window: str = DEFAULT_QUIET) -> bool:
    """True when ``now`` falls inside the window, including one that crosses midnight."""
    start, end = parse_quiet(window)
    moment = now.time()
    if start == end:
        return False
    if start < end:
        return start <= moment < end
    return moment >= start or moment < end


def quiet_ends_at(now: datetime, window: str = DEFAULT_QUIET) -> datetime:
    """When the quiet window that contains ``now`` ends."""
    _, end = parse_quiet(window)
    candidate = datetime.combine(now.date(), end, tzinfo=now.tzinfo)
    if candidate <= now:
        candidate = candidate + timedelta(days=1)
    return candidate


def decide(priority: str, *, now: datetime, quiet: str = DEFAULT_QUIET,
           allow_high_in_quiet: bool = False) -> dict:
    """Deliver now or hold until the window ends, with the channels and the reason."""
    level = str(priority or "").strip().lower()
    if level not in PRIORITIES:
        raise NotificationPolicyError(f"{priority!r} is not a priority; use one of "
                                      + ", ".join(PRIORITIES))
    quiet_now = in_quiet_hours(now, quiet)
    if level == URGENT:
        return {"deliver": True, "channels": list(CHANNELS[URGENT]), "hold_until": None,
                "reason": "urgent is delivered whatever the hour"}
    if not quiet_now:
        return {"deliver": True, "channels": list(CHANNELS[level]), "hold_until": None,
                "reason": "outside quiet hours"}
    if level == HIGH and allow_high_in_quiet:
        return {"deliver": True, "channels": list(CHANNELS[HIGH]), "hold_until": None,
                "reason": "quiet hours, but high notifications are allowed through"}
    until = quiet_ends_at(now, quiet)
    return {"deliver": False, "channels": list(CHANNELS[level]), "hold_until": until,
            "reason": f"quiet hours ({quiet}); held, not dropped, until {until:%H:%M}"}


def describe(decision: dict) -> str:
    """One line for a log or a screen."""
    if decision["deliver"]:
        return "now on " + ", ".join(decision["channels"]) + f" - {decision['reason']}"
    return f"held until {decision['hold_until']:%Y-%m-%d %H:%M} - {decision['reason']}"
