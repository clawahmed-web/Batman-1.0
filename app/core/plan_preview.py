"""What a run would do to this machine, said before any of it happens.

A dry run that only lists titles is not a dry run; the question a person asks is "what will this
touch, and what does it need from me first". So this walks the actions a plan will take, asks the
machine about each one without doing it, and reports where the run would stop.

Two guarantees it is held to:

* nothing is executed. The machine is asked for its permission and its "would", and the executor
  is never called - a test wires an executor that fails loudly if it is reached;
* the preview stops being optimistic at the first thing that is not agreed. Actions after a step
  that needs the person are marked as not reached, rather than shown as if they were ready.

Reads and changes are not the same thing, and the preview says which each step is: a read leaves
the machine as it was, a change does not.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core import device_action

READ = "read"
CHANGE = "change"


class PreviewError(RuntimeError):
    """The run cannot be previewed as asked."""


@dataclass(frozen=True)
class Step:
    """One action, seen from the outside before it happens."""

    kind: str
    what: str
    where: str
    effect: str
    allowed: bool
    reason: str
    would: str
    reached: bool = True

    def as_dict(self) -> dict:
        return {"kind": self.kind, "what": self.what, "where": self.where, "effect": self.effect,
                "allowed": self.allowed, "reason": self.reason, "would": self.would,
                "reached": self.reached}


@dataclass
class Preview:
    """The whole run, and where it would stop."""

    steps: list = field(default_factory=list)
    blocked_at: int | None = None

    def can_run(self) -> bool:
        return self.blocked_at is None

    def needs_agreement(self) -> int:
        return sum(1 for step in self.steps if step.reached and not step.allowed)

    def changes(self) -> int:
        return sum(1 for step in self.steps if step.reached and step.effect == CHANGE)

    def as_list(self) -> list:
        return [step.as_dict() for step in self.steps]


def preview(machine, actions) -> Preview:
    """Walk the actions and report what each would do, without doing any of them."""
    if not isinstance(machine, device_action.Machine):
        raise PreviewError("a preview needs the machine it is about")
    actions = list(actions or ())
    if not actions:
        raise PreviewError("there is nothing to preview")
    for action in actions:
        if not isinstance(action, device_action.Action):
            raise PreviewError("a preview walks actions")

    steps = []
    blocked_at = None
    for index, action in enumerate(actions):
        allowed, reason = machine.allowed(action)
        reached = blocked_at is None
        step = Step(kind=action.kind,
                    what=action.what,
                    where=action.where,
                    effect=READ if action.kind in device_action.READING else CHANGE,
                    allowed=allowed,
                    reason=reason,
                    would=f"{action.kind}: {action.what} in {action.where}",
                    reached=reached)
        steps.append(step)
        if reached and not allowed:
            blocked_at = index
    return Preview(steps=steps, blocked_at=blocked_at)
