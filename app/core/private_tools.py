"""Tools in a private session: off until the person opens exactly one, for exactly one thing.

A private session is not a normal one with a different look. The matrix says tool execution is
off by default there, and that any tool afterwards needs a narrow agreement and a visible audit
trail. This is that rule, with the narrowness made concrete:

* nothing is available when the session opens - not a list with most of it greyed out, an empty
  list;
* only the person opens a tool, and only one at a time: the agreement names the tool, what it is
  for, and the one scope it may touch. A request from the model to open its own tool is refused;
* an agreement is spent by being used, and it expires on its own if it is not;
* a call for another tool, or in another scope, is refused even while an agreement is open;
* every attempt - allowed or refused - lands in the audit list the interface shows, so a person
  can see what was tried and what was stopped;
* closing the session drops whatever was open.

A normal session is untouched by any of this; the switch lives on the session, not on the app.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

PRIVATE = "private"
NORMAL = "normal"
MODES = (PRIVATE, NORMAL)

PERSON = "person"
ASSISTANT = "assistant"

ALLOWED = "allowed"
REFUSED = "refused"

TOOL_OFF = "tool-off"
NOT_GRANTED = "not-granted"
SPENT = "spent"
EXPIRED = "expired"
WRONG_SCOPE = "wrong-scope"
CLOSED = "closed"

MAX_MINUTES = 30


class ToolError(RuntimeError):
    """The tool cannot be opened or called as asked."""


@dataclass(frozen=True)
class Grant:
    """One tool, one purpose, one scope, for a little while, and one use."""

    tool: str
    purpose: str
    scope: str
    at: float
    minutes: int
    spent: bool = False

    def expires_at(self) -> float:
        return self.at + self.minutes * 60

    def live(self, *, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else float(now)
        return not self.spent and now < self.expires_at()


@dataclass
class Toolbox:
    """The tools of one private session, and the trail of everything that was tried."""

    session: str
    mode: str = PRIVATE
    log_path: Path | None = None
    now: float | None = None
    grants: dict = field(default_factory=dict)
    rows: list = field(default_factory=list)
    closed: bool = False

    def __post_init__(self):
        if not isinstance(self.session, str) or not self.session.strip():
            raise ToolError("a toolbox belongs to a session")
        if self.mode not in MODES:
            raise ToolError(f"{self.mode!r} is not a session mode")
        if self.log_path is not None:
            self.log_path = Path(self.log_path)

    # -- what can be called ------------------------------------------------
    def available(self) -> tuple:
        """The tools that can be called right now. Empty until the person opens one."""
        if self.mode == NORMAL:
            return ("*",)
        if self.closed:
            return ()
        return tuple(tool for tool, grant in self.grants.items() if grant.live(now=self._now()))

    def grant(self, tool: str, *, purpose: str, scope: str, by: str, minutes: int = 5) -> Grant:
        """Open exactly one tool for the person, and only the person can do it."""
        if self.closed:
            raise ToolError("the session is closed")
        if by != PERSON:
            raise ToolError("the model cannot open a tool for itself; that is the person's")
        for name, value in (("tool", tool), ("purpose", purpose), ("scope", scope)):
            if not isinstance(value, str) or not value.strip():
                raise ToolError(f"an agreement says its {name}")
        if not isinstance(minutes, int) or not 1 <= minutes <= MAX_MINUTES:
            raise ToolError(f"an agreement lasts between 1 and {MAX_MINUTES} minutes")
        grant = Grant(tool=tool.strip(), purpose=purpose.strip(), scope=scope.strip(),
                      at=self._now(), minutes=minutes)
        self.grants[grant.tool] = grant
        self._record(ALLOWED, grant.tool, grant.scope, "opened for the person", kind="opened")
        return grant

    def revoke(self, tool: str) -> bool:
        if tool not in self.grants:
            return False
        del self.grants[tool]
        self._record(ALLOWED, tool, "", "taken back", kind="revoked")
        return True

    def call(self, tool: str, *, scope: str, by: str = ASSISTANT) -> dict:
        """Try to use a tool. The answer says allowed or refused, and the reason."""
        if self.mode == NORMAL:
            return self._record(ALLOWED, tool, scope, "a normal session", by=by)
        if self.closed:
            return self._record(REFUSED, tool, scope, "the session is closed", by=by,
                                code=CLOSED)
        grant = self.grants.get(tool)
        if grant is None:
            return self._record(REFUSED, tool, scope, "tools are off in a private session",
                                by=by, code=TOOL_OFF)
        if grant.spent:
            return self._record(REFUSED, tool, scope, "the agreement was already used", by=by,
                                code=SPENT)
        if not grant.live(now=self._now()):
            return self._record(REFUSED, tool, scope, "the agreement has expired", by=by,
                                code=EXPIRED)
        if str(scope or "").strip() != grant.scope:
            return self._record(REFUSED, tool, scope,
                                f"the agreement is for {grant.scope}, not {scope}", by=by,
                                code=WRONG_SCOPE)
        self.grants[tool] = Grant(tool=grant.tool, purpose=grant.purpose, scope=grant.scope,
                                  at=grant.at, minutes=grant.minutes, spent=True)
        return self._record(ALLOWED, tool, scope, f"for {grant.purpose}", by=by)

    def audit(self) -> list:
        """What the interface shows: every attempt, in order."""
        return [dict(row) for row in self.rows]

    def close(self) -> None:
        self.closed = True
        self.grants.clear()
        self._record(ALLOWED, "", "", "the session closed", kind="closed")

    # -- bookkeeping -------------------------------------------------------
    def _now(self) -> float:
        return time.monotonic() if self.now is None else float(self.now)

    def _record(self, decision: str, tool: str, scope: str, why: str, *, by: str = PERSON,
                kind: str = "call", code: str = "") -> dict:
        row = {"at": _now(), "session": self.session, "kind": kind, "tool": tool, "scope": scope,
               "decision": decision, "by": by, "why": why}
        if code:
            row["code"] = code
        self.rows.append(row)
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        return row


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_audit(log_path) -> Sequence[dict]:
    path = Path(log_path)
    if not path.is_file():
        return ()
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return tuple(rows)
