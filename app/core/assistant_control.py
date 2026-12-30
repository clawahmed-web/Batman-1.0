"""Stopping an assistant, retrying a failed turn, and copying settings without a surprise.

The matrix asks for four things per assistant: stop, retry, resolve conflicts, and copy
settings from another assistant. Each one is easy to get wrong in a way the person only
notices later, so the rules are about honesty rather than mechanics.

* stopping says what actually happened: a turn that had already finished is reported as
  finished, not as stopped;
* a stop is repeatable and never turns a finished turn back into a running one;
* a retry is only for a turn that failed or was stopped - retrying a turn that worked
  would redo something the person believes is already done;
* a retry keeps the attempt count, so "third time" means the third time;
* copying settings never touches a key the source does not have, and never deletes one
  the target has;
* a key that exists on both sides with different values is a conflict, and copying stops
  with the list of them instead of picking a winner;
* a conflict is settled one key at a time, by name, so nothing is decided by accident.
"""
from __future__ import annotations

RUNNING = "running"
DONE = "done"
FAILED = "failed"
STOPPED = "stopped"

_TURNABLE = (RUNNING,)


class ControlError(RuntimeError):
    """The control action cannot be done as asked."""


def _turn(state: dict, assistant_id: str, turn_id: str) -> dict:
    runs = state.setdefault("runs", {})
    turn = runs.get(turn_id)
    if turn is None or turn.get("assistant") != assistant_id:
        raise ControlError(f"{assistant_id!r} has no turn called {turn_id!r}")
    return turn


def stop(state: dict, assistant_id: str, turn_id: str) -> dict:
    """Stop a turn that is running, and say what really happened."""
    turn = _turn(state, assistant_id, turn_id)
    if turn["state"] in (DONE, STOPPED):
        # Already over: say so rather than taking credit for stopping it.
        return {"turn": turn_id, "stopped": False, "state": turn["state"]}
    turn["state"] = STOPPED
    turn["stopped_by"] = "person"
    return {"turn": turn_id, "stopped": True, "state": STOPPED}


def retry(state: dict, assistant_id: str, turn_id: str) -> dict:
    """Run a failed or stopped turn again. A turn that worked is left alone."""
    turn = _turn(state, assistant_id, turn_id)
    if turn["state"] == DONE:
        raise ControlError(f"the turn {turn_id!r} already finished; retrying it would redo work")
    if turn["state"] == RUNNING:
        raise ControlError(f"the turn {turn_id!r} is still running; stop it first")
    turn["state"] = RUNNING
    turn["attempt"] = int(turn.get("attempt", 1)) + 1
    turn["last_error"] = None
    return {"turn": turn_id, "attempt": turn["attempt"], "state": RUNNING}


def conflicts(settings: dict, source_id: str, target_id: str) -> list:
    """Keys both assistants have set, with different values."""
    source = settings.get(source_id, {})
    target = settings.get(target_id, {})
    return sorted(key for key in source
                  if key in target and source[key] != target[key])


def copy_settings(settings: dict, source_id: str, target_id: str, *,
                  keys=None, overwrite: bool = False) -> dict:
    """Copy settings from one assistant to another, or stop and name the conflicts."""
    if source_id == target_id:
        raise ControlError("copying settings from an assistant onto itself does nothing")
    if source_id not in settings:
        raise ControlError(f"there is no assistant called {source_id!r}")
    if target_id not in settings:
        raise ControlError(f"there is no assistant called {target_id!r}")
    source = settings[source_id]
    target = settings.setdefault(target_id, {})
    wanted = list(keys) if keys is not None else list(source)
    missing = [key for key in wanted if key not in source]
    if missing:
        raise ControlError("the source does not have: " + ", ".join(sorted(missing)))
    clashing = sorted(key for key in wanted
                      if key in target and target[key] != source[key])
    if clashing and not overwrite:
        raise ControlError("these settings differ and would be overwritten: "
                           + ", ".join(clashing)
                           + " - settle them one by one, or copy with overwrite")
    copied = []
    for key in wanted:
        target[key] = source[key]
        copied.append(key)
    return {"copied": sorted(copied), "kept": sorted(set(target) - set(wanted))}


def resolve_conflict(settings: dict, source_id: str, target_id: str, key: str,
                     choice: str) -> dict:
    """Settle one conflicting setting by name: keep the source's value or the target's."""
    if choice not in ("source", "target"):
        raise ControlError("a conflict is settled by keeping either the source or the target")
    source = settings.get(source_id, {})
    target = settings.get(target_id, {})
    if key not in source or key not in target:
        raise ControlError(f"{key!r} is not set on both assistants, so it is not a conflict")
    if choice == "source":
        target[key] = source[key]
    return {"key": key, "value": target[key], "kept": choice}


def status(state: dict, assistant_id: str) -> dict:
    """What this assistant's turns are doing, counted."""
    turns = [turn for turn in state.get("runs", {}).values()
             if turn.get("assistant") == assistant_id]
    counts = {name: 0 for name in (RUNNING, DONE, FAILED, STOPPED)}
    for turn in turns:
        counts[turn["state"]] = counts.get(turn["state"], 0) + 1
    return dict(counts, total=len(turns))
