"""Driving mode: the app says less, asks for less, and puts off what can wait.

The matrix asks for a driving mode on Windows. The point of it is not a bigger font: it
is that a person with both hands on a wheel must not be asked to type, must not be given
a list of ten things to choose from, and must not have a delete confirmed while the car
is moving.

The rules:

* a task that needs typing is refused while driving, and the refusal says why;
* a task that changes or deletes something is not refused - it is put off, and runs only
  after the person has stopped and said so;
* everything else still works, so driving mode is not a lock;
* notifications are limited to the ones that matter, and the rest wait with the deferred
  work;
* the screen it describes has targets big enough to hit without looking, short lists, and
  at most two choices in a question;
* nothing engages or disengages by itself: the person says when they are driving.
"""
from __future__ import annotations

from dataclasses import dataclass, field

OFF = "off"
DRIVING = "driving"

#: Tasks that ask the person to type or read a lot. Refused while driving.
TYPING_TASKS = frozenset({
    "type_text", "write_document", "edit_file", "fill_form", "search_web",
    "browse_files", "read_long_text", "code_helper",
})
#: Tasks that change or remove something. Put off, not refused.
DEFERRED_TASKS = frozenset({
    "delete_files", "send_message", "send_email", "install_app", "update_component",
    "run_command", "transfer_money", "book_travel",
})
#: What the screen looks like while driving.
MIN_TARGET_PX = 88
MAX_LIST_ITEMS = 3
MAX_QUESTION_CHOICES = 2

HIGH_PRIORITY = "high"


class DriveModeError(RuntimeError):
    """Driving mode cannot do what was asked."""


@dataclass
class DriveMode:
    """Whether the person is driving, and what is waiting for them to stop."""

    state: str = OFF
    deferred: list = field(default_factory=list)
    held_notifications: list = field(default_factory=list)

    @property
    def driving(self) -> bool:
        return self.state == DRIVING

    # --- engaging and disengaging ---------------------------------------

    def engage(self) -> dict:
        """Start driving mode. Saying it twice does not restart anything."""
        if self.driving:
            return {"state": self.state, "changed": False}
        self.state = DRIVING
        return {"state": self.state, "changed": True}

    def disengage(self) -> dict:
        """Stop driving mode and hand back what was put off."""
        if not self.driving:
            return {"state": self.state, "changed": False, "deferred": []}
        self.state = OFF
        waiting = list(self.deferred)
        notes = list(self.held_notifications)
        self.deferred.clear()
        self.held_notifications.clear()
        return {"state": self.state, "changed": True, "deferred": waiting,
                "notifications": notes}

    # --- what a task may do ---------------------------------------------

    def allow(self, task: str) -> tuple:
        """Whether a task may run now, and the reason when it may not."""
        if not self.driving:
            return True, "driving mode is off"
        if task in TYPING_TASKS:
            return False, f"{task} needs typing or reading, and the person is driving"
        if task in DEFERRED_TASKS:
            return False, f"{task} changes something, so it waits until they stop"
        return True, "safe to do while driving"

    def submit(self, task: str, detail: str = "") -> dict:
        """Ask to run a task. It runs, it is refused, or it is put off - said plainly."""
        allowed, reason = self.allow(task)
        if allowed:
            return {"task": task, "ran": True, "reason": reason}
        if self.driving and task in DEFERRED_TASKS:
            self.deferred.append({"task": task, "detail": detail})
            return {"task": task, "ran": False, "deferred": True, "reason": reason}
        return {"task": task, "ran": False, "deferred": False, "reason": reason}

    # --- notifications ---------------------------------------------------

    def notify(self, title: str, priority: str = "normal") -> dict:
        """A high-priority notice is shown now; anything else waits for the stop."""
        if not self.driving or priority == HIGH_PRIORITY:
            return {"shown": True, "title": title}
        self.held_notifications.append({"title": title, "priority": priority})
        return {"shown": False, "title": title, "held": True}

    # --- what the screen is ----------------------------------------------

    def screen(self) -> dict:
        """How the interface should look while driving."""
        if not self.driving:
            return {"state": OFF, "min_target_px": 32, "max_list_items": 50,
                    "max_question_choices": 6}
        return {
            "state": DRIVING,
            "min_target_px": MIN_TARGET_PX,
            "max_list_items": MAX_LIST_ITEMS,
            "max_question_choices": MAX_QUESTION_CHOICES,
            "waiting": len(self.deferred),
        }

    def question(self, choices) -> list:
        """Cut a question down to what can be answered without looking for long."""
        choices = list(choices)
        if not self.driving:
            return choices
        if len(choices) > MAX_QUESTION_CHOICES:
            return choices[:MAX_QUESTION_CHOICES]
        return choices
