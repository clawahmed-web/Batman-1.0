"""A multi-step task: the plan, how far it got, and how it stops the moment it is told to.

Freefall drives the computer, and a computer-use task is several steps: open this, type
that, check the result. The matrix asks for a plan, progress, and an immediate stop, and
none of it existed. What makes this safe is not the steps - it is what happens between
them.

The rules:

* the plan is written down before anything runs, so the person can see what will happen
  and what already happened;
* the stop is checked before every step, and handed to each step, so a stop takes effect
  at the next thing that happens rather than after the whole task;
* a step that needs a person's approval does not run without one - the run stops there
  and says which step is waiting, which is also what a dry run needs;
* a step that fails stops the run and keeps the error; the steps after it are recorded as
  not run rather than left looking pending;
* a stopped or failed run can be picked up again from where it stopped, and the results
  it already has are kept;
* a plan with no steps, or two steps with the same id, is refused before it runs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

PENDING = "pending"
DONE = "done"
FAILED = "failed"
NOT_RUN = "not_run"

RUNNING = "running"
FINISHED = "finished"
STOPPED = "stopped"
FAILED_RUN = "failed"
NEEDS_APPROVAL = "needs_approval"


class PlanError(RuntimeError):
    """The plan cannot be built or run as asked."""


@dataclass
class Step:
    """One thing the task does. A step that needs a person says so."""

    id: str
    title: str
    approval: bool = False
    state: str = PENDING
    result: object = None
    error: str | None = None

    def __post_init__(self):
        if not str(self.id).strip():
            raise PlanError("a step needs an id")
        if not str(self.title).strip():
            raise PlanError(f"the step {self.id!r} needs a title a person can read")


@dataclass
class Plan:
    """The steps, in order, and what has happened to them."""

    steps: list = field(default_factory=list)
    status: str = PENDING
    stopped_at: str | None = None

    def __post_init__(self):
        if not self.steps:
            raise PlanError("a plan with no steps is not a plan")
        seen = set()
        for step in self.steps:
            if step.id in seen:
                raise PlanError(f"two steps share the id {step.id!r}")
            seen.add(step.id)

    # --- what the person is shown ----------------------------------------

    @property
    def total(self) -> int:
        return len(self.steps)

    @property
    def done_count(self) -> int:
        return sum(1 for step in self.steps if step.state == DONE)

    def progress(self) -> dict:
        """How far it got, in the terms a progress bar and a person both need."""
        return {
            "status": self.status,
            "done": self.done_count,
            "total": self.total,
            "percent": round(100 * self.done_count / self.total),
            "next": self.next_step().id if self.next_step() else None,
            "stopped_at": self.stopped_at,
        }

    def next_step(self):
        for step in self.steps:
            if step.state == PENDING:
                return step
        return None

    def summary(self) -> list:
        return [{"id": step.id, "title": step.title, "state": step.state,
                 "error": step.error} for step in self.steps]


def run(plan: Plan, step_runner, *, should_stop=None, approved=None) -> Plan:
    """Run the steps in order, stopping the moment there is a reason to.

    ``step_runner(step, should_stop)`` does one step and returns its result. ``should_stop()``
    answers whether to stop now; it is checked before every step and handed to the step.
    ``approved(step)`` answers whether a step that needs a person has been agreed to.
    """
    if plan.status == FINISHED:
        raise PlanError("this plan already finished; there is nothing to run")
    stop = should_stop or (lambda: False)
    agreed = approved or (lambda step: not step.approval)
    plan.status = RUNNING
    plan.stopped_at = None
    for step in plan.steps:
        if step.state in (DONE, NOT_RUN):
            continue
        if stop():
            plan.status = STOPPED
            plan.stopped_at = step.id
            return plan
        if step.approval and not agreed(step):
            plan.status = NEEDS_APPROVAL
            plan.stopped_at = step.id
            return plan
        try:
            step.result = step_runner(step, stop)
        except Exception as exc:  # a failing step is a stopped run, not a crash
            step.state = FAILED
            step.error = f"{type(exc).__name__}: {exc}"
            plan.status = FAILED_RUN
            plan.stopped_at = step.id
            _mark_rest_not_run(plan)
            return plan
        step.state = DONE
        # A step can ask to stop on the way out, and that is honoured before the next one.
        if stop():
            plan.status = STOPPED
            plan.stopped_at = _next_pending_id(plan)
            return plan
    plan.status = FINISHED
    return plan


def _next_pending_id(plan: Plan):
    step = plan.next_step()
    return step.id if step else None


def _mark_rest_not_run(plan: Plan) -> None:
    seen_failure = False
    for step in plan.steps:
        if step.state == FAILED:
            seen_failure = True
            continue
        if seen_failure and step.state == PENDING:
            step.state = NOT_RUN


def resume(plan: Plan, step_runner, *, should_stop=None, approved=None) -> Plan:
    """Pick a stopped or failed run up from the step it stopped at."""
    if plan.status == FINISHED:
        raise PlanError("this plan already finished; there is nothing to resume")
    for step in plan.steps:
        if step.state in (FAILED, NOT_RUN):
            step.state = PENDING
            step.error = None
    plan.status = PENDING
    return run(plan, step_runner, should_stop=should_stop, approved=approved)


def dry_run(plan: Plan) -> list:
    """What would happen, step by step, without doing any of it."""
    return [{"id": step.id, "title": step.title, "approval": step.approval}
            for step in plan.steps if step.state == PENDING]
