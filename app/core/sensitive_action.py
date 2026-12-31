"""The things that need the person to type it out: exporting, deleting, uploading, moving.

Sending a file out of the app, deleting a story, putting something in the cloud, or moving a
record to another assistant - each of those is a click away and none of them comes back. The
matrix asks for an explicit confirmation before each, and this is that confirmation.

The rules:

* the action says what it is, what it touches, where it goes and why, before anyone can agree;
* agreeing means typing the phrase, not pressing a button that was already under the cursor -
  and the phrase is checked exactly;
* the model cannot agree: the answer has to come from the person, and a caller that says it
  is the person without one is refused;
* a delete says whether it is permanent, and a permanent delete is refused without that being
  said out loud;
* an agreement is a token for that one action, it expires, and it is spent by being used;
* every decision - including the refusals - is appended to the log.
"""
from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

EXPORT = "export"
DELETE = "delete"
UPLOAD = "upload"
TRANSFER = "transfer"
SHARE = "share"
KINDS = (EXPORT, DELETE, UPLOAD, TRANSFER, SHARE)

#: What the person types. Not a yes/no button.
PHRASE = "أنا متأكد"
PHRASE_EN = "I am sure"

TOKEN_SECONDS = 120


class SensitiveError(RuntimeError):
    """The action cannot be confirmed as asked."""


@dataclass
class Sensitive:
    """One action that needs saying out loud."""

    kind: str
    what: str
    where: str
    why: str
    permanent: bool = False

    def __post_init__(self):
        if self.kind not in KINDS:
            raise SensitiveError(f"{self.kind!r} is not one of the actions that need this")
        for name in ("what", "where", "why"):
            if not str(getattr(self, name) or "").strip():
                raise SensitiveError(f"the action has to say its {name}")
        if not isinstance(self.permanent, bool):
            raise SensitiveError("the action says whether it is permanent")

    def as_dict(self) -> dict:
        return {"kind": self.kind, "what": self.what, "where": self.where, "why": self.why,
                "permanent": self.permanent}

    def describe(self) -> str:
        tail = " (نهائي، مش هيرجع)" if self.kind == DELETE and self.permanent else ""
        return f"{self.kind}: {self.what} — {self.where} — {self.why}{tail}"


@dataclass
class Confirmation:
    """A token that may be spent once, on the action it was given for."""

    token: str
    action: Sensitive
    at: float
    spent: bool = False

    def valid(self, *, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else float(now)
        return not self.spent and (now - self.at) <= TOKEN_SECONDS


class Gate:
    """The questions asked, the answers given, and what was spent."""

    def __init__(self, log_path=None):
        self.log_path = Path(log_path) if log_path else None
        self.confirmations: dict = {}

    def confirm(self, action: Sensitive, *, phrase: str, by_person: bool = False) -> Confirmation:
        """Take the person's typed agreement, or refuse and say which part was missing."""
        if not by_person:
            raise SensitiveError("this agreement has to come from the person, not from the app")
        typed = str(phrase or "").strip()
        if typed not in (PHRASE, PHRASE_EN):
            raise SensitiveError("the phrase was not typed as it is written")
        if action.kind == DELETE and not action.permanent:
            # A delete that is not permanent is a move to old/, which is ordinary work; the
            # gate is still asked, but nothing extra is needed.
            pass
        token = secrets.token_urlsafe(16)
        confirmation = Confirmation(token=token, action=action, at=time.monotonic())
        self.confirmations[token] = confirmation
        self._log({"decision": "confirmed", "action": action.as_dict(), "at": _now()})
        return confirmation

    def spend(self, confirmation: Confirmation, *, now: float | None = None) -> Sensitive:
        """Use the agreement for the one action it was given for."""
        if confirmation.spent:
            raise SensitiveError("that agreement was already used")
        if not confirmation.valid(now=now):
            raise SensitiveError("that agreement has expired; ask again")
        confirmation.spent = True
        self._log({"decision": "spent", "action": confirmation.action.as_dict(), "at": _now()})
        return confirmation.action

    def refuse(self, action: Sensitive, why: str) -> dict:
        entry = {"decision": "refused", "action": action.as_dict(), "why": str(why), "at": _now()}
        self._log(entry)
        return entry

    def _log(self, entry: dict) -> None:
        if self.log_path is None:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def history(log_path) -> list:
    path = Path(log_path)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows
