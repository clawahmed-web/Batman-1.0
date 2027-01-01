"""Workflows as data: a trigger, conditions, actions, loops and delays that can be checked.

The matrix asks for a Workflow Builder - drag and drop, bindings, save, import and
export - and none of it exists. The part that can be built and tested without a screen
is the workflow itself: what a workflow is, what makes one invalid, how it is saved and
loaded, and what it would do before it does anything.

The rules:

* a workflow is a trigger, a list of steps and a version, and every step says what kind
  it is: condition, action, delay or loop;
* a step that is not one of those is refused; so is a loop without a bounded count, a
  delay without a duration, a condition without a field and an operator, and an action
  that names a tool the app does not have (the tool list comes from ``capabilities``,
  so a workflow cannot call something that does not exist);
* a secret never lives in a workflow: a step that names a token, password or key is
  refused and told to use the vault's name instead;
* export writes the workflow with a digest of its own content, and import refuses a
  file whose digest does not match what it carries - a workflow edited on the way is
  not loaded;
* a dry run says which actions would run, in order, against a context, and calls
  nothing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from core import capabilities

FORMAT = "batman-workflow"
FORMAT_VERSION = 1
STEP_KINDS = ("condition", "action", "delay", "loop")
TRIGGER_KINDS = ("manual", "schedule", "event")
OPERATORS = ("equals", "not_equals", "contains", "greater_than", "less_than", "exists")
SECRET_WORDS = ("token", "password", "passwd", "secret", "api_key", "apikey", "private_key")


class WorkflowError(RuntimeError):
    """The workflow cannot be read, trusted, or run."""


def _digest(body: dict) -> str:
    payload = {key: value for key, value in body.items() if key != "digest"}
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _check_no_secrets(step: dict, index: int) -> None:
    params = step.get("params") or {}
    if not isinstance(params, dict):
        raise WorkflowError(f"step {index} has params that are not a mapping")
    for name in params:
        lowered = str(name).lower()
        if any(word in lowered for word in SECRET_WORDS):
            raise WorkflowError(
                f"step {index} names {name!r}; a workflow never carries a secret - "
                "store it in the vault and pass its name"
            )


def validate(workflow: dict) -> dict:
    """Check a workflow and return it, or raise with the first thing that is wrong."""
    if not isinstance(workflow, dict):
        raise WorkflowError("a workflow has to be a mapping")
    if not str(workflow.get("id") or "").strip():
        raise WorkflowError("a workflow needs an id")
    if not str(workflow.get("name") or "").strip():
        raise WorkflowError("a workflow needs a name")
    trigger = workflow.get("trigger")
    if not isinstance(trigger, dict) or trigger.get("kind") not in TRIGGER_KINDS:
        raise WorkflowError("a workflow needs a trigger of kind " + ", ".join(TRIGGER_KINDS))
    steps = workflow.get("steps")
    if not isinstance(steps, list) or not steps:
        raise WorkflowError("a workflow needs at least one step")
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise WorkflowError(f"step {index} is not a mapping")
        kind = step.get("kind")
        if kind not in STEP_KINDS:
            raise WorkflowError(f"step {index} has kind {kind!r}; use one of "
                                + ", ".join(STEP_KINDS))
        _check_no_secrets(step, index)
        if kind == "condition":
            if not str(step.get("field") or "").strip():
                raise WorkflowError(f"condition {index} has no field")
            if step.get("operator") not in OPERATORS:
                raise WorkflowError(f"condition {index} has operator {step.get('operator')!r}")
        elif kind == "action":
            tool = step.get("tool")
            if tool not in capabilities.TOOLS:
                raise WorkflowError(f"action {index} names a tool the app does not have: {tool!r}")
        elif kind == "delay":
            seconds = step.get("seconds")
            if not isinstance(seconds, (int, float)) or seconds <= 0:
                raise WorkflowError(f"delay {index} needs a positive number of seconds")
        elif kind == "loop":
            count = step.get("count")
            if not isinstance(count, int) or count <= 0 or count > 1000:
                raise WorkflowError(f"loop {index} needs a count between 1 and 1000")
            inner = step.get("steps")
            if not isinstance(inner, list) or not inner:
                raise WorkflowError(f"loop {index} has no steps inside it")
            for inner_index, inner_step in enumerate(inner):
                if not isinstance(inner_step, dict) or inner_step.get("kind") not in STEP_KINDS:
                    raise WorkflowError(f"loop {index} step {inner_index} has no known kind")
                _check_no_secrets(inner_step, f"{index}.{inner_index}")
    return workflow


def export(workflow: dict, path) -> Path:
    """Write a validated workflow with its digest, so an edited file is caught."""
    body = dict(validate(workflow))
    body["format"] = FORMAT
    body["format_version"] = FORMAT_VERSION
    body["digest"] = _digest(body)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def load(path) -> dict:
    """Read a workflow and refuse one whose digest does not match its content."""
    path = Path(path)
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WorkflowError(f"no workflow at {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise WorkflowError(f"the workflow cannot be read: {exc}") from exc
    if body.get("format") != FORMAT:
        raise WorkflowError("that file is not a workflow this app knows")
    stored = body.get("digest")
    if stored != _digest(body):
        raise WorkflowError("the workflow was changed after it was saved; refusing to load it")
    return validate(body)


def dry_run(workflow: dict, context: dict | None = None) -> dict:
    """What would run, in order, against a context - and nothing is called."""
    workflow = validate(workflow)
    context = dict(context or {})
    plan: list[str] = []
    skipped: list[str] = []

    def walk(steps, prefix=""):
        for index, step in enumerate(steps):
            label = f"{prefix}{index}:{step['kind']}"
            if step["kind"] == "condition":
                field = step["field"]
                value = context.get(field)
                operator = step["operator"]
                passed = {
                    "exists": value is not None,
                    "equals": value == step.get("value"),
                    "not_equals": value != step.get("value"),
                    "contains": isinstance(value, (str, list)) and step.get("value") in value,
                    "greater_than": isinstance(value, (int, float)) and value > (step.get("value") or 0),
                    "less_than": isinstance(value, (int, float)) and value < (step.get("value") or 0),
                }[operator]
                (plan if passed else skipped).append(
                    f"{label} {field} {operator} {step.get('value')!r} -> {'yes' if passed else 'no'}")
                if not passed:
                    # A failed condition stops the rest of this list, as a workflow expects.
                    return False
            elif step["kind"] == "action":
                plan.append(f"{label} tool={step['tool']}")
            elif step["kind"] == "delay":
                plan.append(f"{label} wait={step['seconds']}s")
            elif step["kind"] == "loop":
                plan.append(f"{label} repeat={step['count']}x")
                for _ in range(step["count"]):
                    if walk(step["steps"], prefix=label + "/") is False:
                        break
        return True

    walk(workflow["steps"])
    return {"workflow": workflow["id"], "steps": plan, "skipped": skipped,
            "actions": [step.split("tool=")[1] for step in plan if "tool=" in step]}


#: Said on every preview, because the app has no workflow executor and a preview that implied
#: otherwise would be the exact fault this project keeps fixing.
NOTHING_RUNS = "nothing here runs the steps - there is no workflow executor in the app yet"


def describe(workflow: dict, context: dict | None = None) -> dict:
    """A workflow said in the order it would run, and what it would touch.

    The dry run already knows the order; this is the shape a screen can draw and a test can hold:
    the name, the trigger, the steps in order, what was skipped because a condition said no, the
    tools it would use, and the line that says none of it runs here.
    """
    workflow = validate(workflow)
    plan = dry_run(workflow, context)
    return {
        "id": workflow["id"],
        "name": workflow["name"],
        "trigger": str((workflow.get("trigger") or {}).get("kind") or ""),
        "steps": plan["steps"],
        "skipped": plan["skipped"],
        "actions": plan["actions"],
        "note": NOTHING_RUNS,
    }
