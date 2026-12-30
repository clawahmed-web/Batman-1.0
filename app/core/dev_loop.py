"""The whole loop, in one place: problem, proposal, agreement, branch, tests, report.

Each piece already exists on its own - the model's proposal, the machine's agreement, the
engine's branch and test run. This is what puts them in order, and the order is the point:
nothing is applied before a person has agreed to what will be done on their machine, and
nothing is kept unless the project's own tests pass.

The rules:

* the loop starts with a proposal, and a model that is not sure ends it there: nothing is
  written, nothing is agreed, nothing runs;
* before the machine is used, the loop says what it is about to do and waits for the
  agreement that kind of action needs; without it the loop stops and says so;
* a dry run goes all the way to the last step and changes nothing: no branch, no file, no
  command - just the list of what would happen;
* the real run applies on a branch of the engine's own, runs the tests, keeps the branch
  when they pass and throws it away when they do not;
* every ending is a word a person can read: green, red, not sure, waiting for them, or
  stopped - and stopping is checked before every step, not after the work is done.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from core import dev_apply, dev_propose, device_action

GREEN = "green"
RED = "red"
NOT_SURE = "not_sure"
NEEDS_AGREEMENT = "needs_agreement"
STOPPED = "stopped"


def run_loop(problem: str, *, files, ask, branch: str, machine: device_action.Machine,
             repo, test_command, log_path, dry_run: bool = True,
             threshold: float = dev_propose.DEFAULT_THRESHOLD) -> dict:
    """One turn of the loop, from the problem to the word that says how it ended."""
    steps = []

    def step(name: str, detail: str, **extra) -> None:
        steps.append(dict({"step": name, "detail": detail}, **extra))

    if getattr(machine, "stopped", False):
        return _finish(STOPPED, steps, log_path, problem=problem,
                       reason="the person stopped the loop")

    try:
        proposal = dev_propose.propose(problem, files=files, ask=ask, branch=branch,
                                      threshold=threshold)
    except dev_propose.NotSure as unsure:
        step("propose", "the model is not sure", reason=unsure.reason)
        return _finish(NOT_SURE, steps, log_path, problem=problem, reason=unsure.reason)
    step("propose", "the model proposed a change", files=proposal.plan.files,
         confidence=proposal.confidence)

    test_action = device_action.Action(
        kind="run_tests", what="run the project's tests", where=str(repo),
        why="to see whether the change works")
    allowed, reason = machine.allowed(test_action)
    step("agree", reason, allowed=allowed)
    if getattr(machine, "stopped", False):
        return _finish(STOPPED, steps, log_path, problem=problem,
                       reason="the person stopped the loop")
    if not allowed:
        return _finish(NEEDS_AGREEMENT, steps, log_path, problem=problem,
                       question=device_action.describe(test_action), reason=reason)

    if dry_run:
        step("apply", "would write the change on its own branch", branch=branch,
             files=proposal.plan.files)
        step("test", "would run the project's tests and read the result")
        return _finish(GREEN, steps, log_path, problem=problem, proposal=proposal.as_dict(),
                       dry_run=True)

    attempt = dev_apply.apply_and_test(repo, proposal.plan, proposal.changes,
                                      test_command=test_command, log_path=log_path)
    step("apply", "the change was applied on its own branch", branch=attempt.branch)
    step("test", attempt.note, tests_ran=attempt.tests_ran,
         failed=attempt.failed_tests)
    outcome = GREEN if attempt.outcome == dev_apply.GREEN else RED
    if outcome == GREEN:
        step("report", "the branch is kept and a pull request can be opened")
    else:
        step("report", "the branch was thrown away and the tree is back where it was")
    return _finish(outcome, steps, log_path, problem=problem, proposal=proposal.as_dict(),
                   attempt=attempt.as_dict())


def _finish(outcome: str, steps: list, log_path, **extra) -> dict:
    result = {"outcome": outcome, "steps": steps,
              "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    result.update({key: value for key, value in extra.items() if value is not None})
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
    return result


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
