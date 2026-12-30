"""How much the assistant may do on its own: suggest, ask, or just do it.

The matrix asks for three degrees of autonomy per task. The dangerous one is the third:
"do it without asking" is fine for a weather lookup and not fine for deleting a folder,
and the difference has to live in code rather than in good intentions.

The rules:

* everything starts at suggest, and the assistant does not move itself up;
* a level is granted per task, so trusting the assistant with one thing is not trusting
  it with everything;
* the third degree needs a person's explicit agreement, every time it is set;
* a task that changes, removes, sends or spends is never raised above ask, whatever the
  person asks for - the answer is "ask", with the reason;
* at suggest the assistant proposes and does not run; at ask it runs only with a yes in
  hand; at do-it it runs and records that it did;
* what ran without asking is written down, so the person can read it afterwards.
"""
from __future__ import annotations

import time

SUGGEST = "suggest"
CONFIRM = "confirm"
AUTO = "auto"
LEVELS = (SUGGEST, CONFIRM, AUTO)

#: Tasks that change, remove, send or spend. Never automatic, whoever asks.
NEVER_AUTOMATIC = frozenset({
    "delete_files", "send_message", "send_email", "transfer_money", "install_app",
    "update_component", "run_command", "book_travel", "share_file", "change_settings",
})


class AutonomyError(RuntimeError):
    """The level cannot be set or used as asked."""


def _check_level(level: str) -> str:
    if level not in LEVELS:
        raise AutonomyError(f"{level!r} is not a degree of autonomy")
    return level


class Autonomy:
    """The level granted per task, and the record of what ran on its own."""

    def __init__(self):
        self.levels: dict = {}
        self.ran_alone: list = []

    # --- setting the level ------------------------------------------------

    def level_for(self, task: str) -> str:
        """A task nobody has decided about is a suggestion, not an action."""
        if not str(task or "").strip():
            raise AutonomyError("a task needs a name")
        return self.levels.get(task, SUGGEST)

    def set_level(self, task: str, level: str, *, agreed_by_person: bool = False) -> str:
        """Raise or lower what the assistant may do with one task."""
        _check_level(level)
        self.level_for(task)
        if level == AUTO:
            if task in NEVER_AUTOMATIC:
                raise AutonomyError(
                    f"{task} changes something, so it is never automatic; the most it gets is ask")
            if not agreed_by_person:
                raise AutonomyError("going automatic needs the person to agree to it")
        self.levels[task] = level
        return level

    def tasks_at(self, level: str) -> list:
        _check_level(level)
        return sorted(task for task in self.levels if self.levels[task] == level)

    # --- deciding what happens --------------------------------------------

    def decide(self, task: str, *, approved: bool = False) -> dict:
        """What the assistant does with this task now, and why."""
        level = self.level_for(task)
        if level == SUGGEST:
            return {"task": task, "level": level, "run": False, "ask": False,
                    "why": "at this level the assistant proposes and does not act"}
        if level == CONFIRM:
            if approved:
                return {"task": task, "level": level, "run": True, "ask": False,
                        "why": "the person said yes"}
            return {"task": task, "level": level, "run": False, "ask": True,
                    "why": "this task needs a yes first"}
        return {"task": task, "level": level, "run": True, "ask": False,
                "why": "the person allowed this task to run on its own"}

    def record(self, task: str, detail: str = "") -> dict:
        """Write down something that ran without being asked about."""
        if self.level_for(task) != AUTO:
            raise AutonomyError("only a task allowed to run on its own is recorded here")
        entry = {"task": task, "detail": detail,
                 "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self.ran_alone.append(entry)
        return entry

    def report(self) -> list:
        """What ran without asking, newest last, for the person to read."""
        return list(self.ran_alone)
