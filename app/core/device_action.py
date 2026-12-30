"""What the assistant may do on the person's own machine, and what it must ask first.

The loop ends with a change that has to be tried on a real computer: run a command, read a
log, download something, install it, open the app. Each of those is a different amount of
risk, and the difference has to be written down rather than judged in the moment.

The rules:

* every action is one of a short list of kinds, and a kind nobody defined cannot be done;
* an action is described by what it does, where, and why - in words a person can judge -
  before it is allowed anywhere near the machine;
* the kinds that only read run once the person has agreed to the session; the kinds that
  change something need their own agreement, every time;
* a download says the name, size, source and checksum before it starts, and a file that
  is meant to run without a checksum is refused outright;
* the actions that carry money, messages, accounts or deletion do not exist here at all -
  not as a permission to be granted, but as a kind that was never defined;
* everything that runs is written to a log: what, where, why, who agreed and when;
* with no executor, nothing runs: the same decisions come back as a dry run, which is how
  the whole loop can be checked without touching a machine.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

#: Kinds that only read. Agreed once for the session.
READING = ("read_log", "run_tests", "read_file")
#: Kinds that change the machine. Agreed each time.
CHANGING = ("run_command", "download", "install", "edit_outside_repo", "launch_app")
KINDS = READING + CHANGING

#: Never defined, so they cannot be requested at all.
FORBIDDEN_WORDS = ("payment", "money", "transfer", "send_message", "send_email",
                   "delete", "remove", "account", "password", "credential", "signing")

REQUIRED_FIELDS = ("kind", "what", "where", "why")


class DeviceError(RuntimeError):
    """The action cannot be done as asked."""


@dataclass
class Action:
    """One thing to do on the machine, described so a person can judge it."""

    kind: str
    what: str
    where: str
    why: str
    detail: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise DeviceError(f"{self.kind!r} is not a kind of action this app can take")
        for name in ("what", "where", "why"):
            if not str(getattr(self, name) or "").strip():
                raise DeviceError(f"an action has to say its {name}")
        text = (str(self.what) + " " + str(self.where)).lower()
        for word in FORBIDDEN_WORDS:
            if word in text:
                raise DeviceError(f"an action touching {word!r} is not something this app does")
        if self.kind == "download":
            missing = [key for key in ("name", "size", "source", "sha256")
                       if not str(self.detail.get(key) or "").strip()]
            if missing:
                raise DeviceError("a download says its " + ", ".join(missing) + " before it starts")

    def as_dict(self) -> dict:
        return {"kind": self.kind, "what": self.what, "where": self.where, "why": self.why,
                "detail": dict(self.detail)}


class Machine:
    """What has been agreed, what has run, and the log of both."""

    def __init__(self, log_path=None, executor=None):
        self.session_agreed = False
        self.approved: set = set()
        self.log_path = Path(log_path) if log_path else None
        self.executor = executor
        self.stopped = False

    # --- agreeing ---------------------------------------------------------

    def agree_to_session(self) -> None:
        """Agree to the reading actions for this session."""
        self.session_agreed = True

    def agree(self, action: Action) -> None:
        """Agree to one changing action, by the exact thing it says it will do.

        This is called from ``decide``, which is called from the screen a person is looking
        at. Nothing in the loop calls it, so a model cannot agree on the person's behalf.
        """
        self.approved.add(_fingerprint(action))

    def decide(self, action: Action, answer: str, *, by: str = "person") -> dict:
        """Record what the person chose on the approval screen: yes, no, or stop."""
        answer = str(answer or "").strip().lower()
        if answer not in ("approve", "reject", "stop"):
            raise DeviceError(f"{answer!r} is not one of the three answers a person can give")
        if answer == "approve":
            self.agree(action)
        if answer == "stop":
            self.stopped = True
        entry = {"decision": answer, "by": by, "action": action.as_dict(), "at": _now()}
        self._log(entry)
        return entry

    def allowed(self, action: Action) -> tuple:
        if action.kind in READING:
            return self.session_agreed, ("the session is agreed" if self.session_agreed
                                         else "the person has not agreed to read this machine")
        if _fingerprint(action) in self.approved:
            return True, "the person agreed to this action"
        return False, "this changes the machine, so it needs its own agreement"

    # --- doing ------------------------------------------------------------

    def do(self, action: Action, *, dry_run: bool = True) -> dict:
        """Run the action if it is agreed, or say exactly what would happen."""
        allowed, reason = self.allowed(action)
        entry = {"action": action.as_dict(), "allowed": allowed, "reason": reason,
                 "ran": False, "dry_run": dry_run, "at": _now()}
        if not allowed:
            self._log(entry)
            return entry
        if dry_run or self.executor is None:
            entry["would"] = f"{action.kind}: {action.what} in {action.where}"
            self._log(entry)
            return entry
        try:
            entry["result"] = self.executor(action)
            entry["ran"] = True
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        self._log(entry)
        return entry

    def _log(self, entry: dict) -> None:
        if self.log_path is None:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def _fingerprint(action: Action) -> str:
    return "|".join([action.kind, action.what, action.where])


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


def describe(action: Action) -> str:
    """The question a person is asked, in one line they can answer."""
    return (f"{action.kind}: {action.what} — in {action.where} — because {action.why}")
