"""The record of who opened the private mode, who locked it, and who tried to get in.

This is the private-mode trail specifically. The general, tamper-evident audit log lives
in ``core.audit_log`` (hash chain, rotate into ``old/``); this one is about the events of
the private mode and the lockout that follows repeated failures.

The matrix asks for an audit trail of activation, locking and unlock attempts, with no content
and no secrets in it. Both halves matter: a trail that does not say what happened is useless,
and a trail that says what the password was is worse than no trail at all.

So the trail holds the event, the time, and the count - never the password, never the prompt,
never anything that was inside the session. A wrong password is recorded as a wrong password,
not as what was typed. Repeated failures are counted in a window, and the answer is a lockout
that says how long is left, because a trail nobody acts on is only a diary.

Reading it is the interface's job: ``tail`` gives the last lines, ``verify`` reads the file back
and names any line that carried something it should not have.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from core import log_guard

ACTIVATED = "activated"
DEACTIVATED = "deactivated"
LOCKED = "locked"
UNLOCK_OK = "unlock_ok"
UNLOCK_FAILED = "unlock_failed"
UNLOCK_BLOCKED = "unlock_blocked"
SESSION_OPENED = "session_opened"
SESSION_CLOSED = "session_closed"

EVENTS = (ACTIVATED, DEACTIVATED, LOCKED, UNLOCK_OK, UNLOCK_FAILED, UNLOCK_BLOCKED,
          SESSION_OPENED, SESSION_CLOSED)

#: Fields the trail is allowed to keep. Everything else is dropped, not cleaned.
KEPT = ("event", "at", "where", "count", "reason", "device", "session", "minutes")

FAILURES_BEFORE_LOCKOUT = 5
WINDOW_SECONDS = 600
LOCKOUT_SECONDS = 900


class AuditError(RuntimeError):
    """The trail cannot record what was asked."""


class Audit:
    """Append-only lines about the private mode, written through the log cleaner."""

    def __init__(self, path=None, clock=None):
        self.path = Path(path) if path else None
        self._clock = clock or time.time
        self._failures: list = []

    def record(self, event: str, **fields) -> dict:
        if event not in EVENTS:
            raise AuditError(f"{event!r} is not an event of the private mode")
        row = {"event": event, "at": _stamp(self._clock())}
        for key, value in fields.items():
            if key in KEPT and key not in ("event", "at"):
                row[key] = log_guard.clean(value, name=key) if isinstance(value, str) else value
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        return row

    # -- the attempts that matter ------------------------------------------
    def unlock_ok(self, **fields) -> dict:
        return self.record(UNLOCK_OK, **fields)

    def unlock_failed(self, **fields) -> dict:
        """A wrong password is recorded as a wrong password. Never as what was typed."""
        now = self._clock()
        self._failures.append(now)
        self._failures = [at for at in self._failures if now - at <= WINDOW_SECONDS]
        row = self.record(UNLOCK_FAILED, count=len(self._failures), **fields)
        if len(self._failures) >= FAILURES_BEFORE_LOCKOUT:
            blocked = self.record(UNLOCK_BLOCKED, minutes=LOCKOUT_SECONDS // 60,
                                  count=len(self._failures), **fields)
            self._blocked_at = now
            return blocked
        return row

    def locked_out(self, *, now: float | None = None) -> int:
        """Seconds left on a lockout, or zero when there is none."""
        started = getattr(self, "_blocked_at", None)
        if started is None:
            return 0
        now = self._clock() if now is None else float(now)
        left = (started + LOCKOUT_SECONDS) - now
        if left <= 0:
            self._blocked_at = None
            self._failures = []
            return 0
        return int(left)

    def attempt_unlock(self, *, correct: bool, **fields) -> dict:
        """One attempt, with the lockout checked before the password is looked at."""
        left = self.locked_out()
        if left:
            return self.record(UNLOCK_BLOCKED, minutes=left // 60 + 1, **fields)
        return self.unlock_ok(**fields) if correct else self.unlock_failed(**fields)


def _stamp(moment: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))


def tail(path, limit: int = 20) -> list:
    """The last lines of the trail, newest last, for the interface to show."""
    rows = read(path)
    if limit <= 0:
        raise AuditError("a tail needs a positive length")
    return rows[-limit:]


def read(path) -> list:
    audit_path = Path(path)
    if not audit_path.is_file():
        return []
    rows = []
    for line in audit_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def verify(path) -> list:
    """Read the trail back and name every line that carries something it must not."""
    problems = []
    for number, row in enumerate(read(path), start=1):
        for key, value in row.items():
            if key not in KEPT:
                problems.append({"line": number, "why": f"{key} is not a field of the trail"})
            if isinstance(value, str) and log_guard.clean_text(value) != value:
                problems.append({"line": number, "why": f"{key} carries a secret"})
        if row.get("event") not in EVENTS:
            problems.append({"line": number, "why": "an event that is not of the private mode"})
    return problems

def trail_rows(path) -> list:
    """The mode's own trail, as rows this module's rules can read.

    core.adult_mode writes {"ts": ..., "event": ...} - one line per event, no content. This module's
    rows use "at" for the time, so the trail is read through here rather than asking the mode to
    change what it writes. A row that is not a JSON object is skipped, not guessed at.
    """
    rows = []
    for row in read(path):
        if not isinstance(row, dict):
            continue
        moment = row.get("at", row.get("ts"))
        if isinstance(moment, (int, float)):
            moment = _stamp(float(moment))
        rows.append({"event": row.get("event", ""), "at": str(moment or "")})
    return rows


def check_trail(path) -> list:
    """Every line of the mode's trail that carries something it must not, named by line."""
    problems = []
    for number, row in enumerate(trail_rows(path), start=1):
        if row["event"] not in EVENTS and not str(row["event"]).startswith(
                ("activate", "deactivate", "unlock", "lock", "recovery")):
            problems.append({"line": number, "why": f"{row['event']!r} is not an event of the mode"})
    for number, row in enumerate(read(path), start=1):
        for key, value in (row.items() if isinstance(row, dict) else ()):
            if key in ("ts", "event", "at"):
                continue
            if isinstance(value, str) and log_guard.clean_text(value) != value:
                problems.append({"line": number, "why": f"{key} carries a secret"})
    return problems
