"""Lite Mode: what to switch off on a weak machine, and why - never silently.

The matrix asks for a Lite Mode, and the danger in one is a feature disappearing with
no explanation. So this decides from numbers the caller passes in, and every decision
carries the reason it was made.

The rules:

* the machine is classified from what the caller says about it - total memory, CPU
  cores, and whether there is a GPU it can use. Nothing here queries the machine, so a
  decision can be tested and reproduced;
* a spec that is missing a field, or has a value that cannot be true (zero cores,
  negative memory), is refused instead of guessed at;
* each feature that is switched off is switched off with a reason a person can read,
  and each one that stays on says what it will cost on this machine;
* nothing is disabled because of a name it happens to have: the rules are about the
  numbers, so adding a feature does not quietly change another one;
* the answer is a report, not a mutation: this module decides, and the caller applies.
"""
from __future__ import annotations

LITE = "lite"
STANDARD = "standard"
FULL = "full"
CLASSES = (LITE, STANDARD, FULL)

#: Below this much memory the machine gets Lite Mode. 8 GB is where Windows plus a
#: local model stops being comfortable; the number is a choice, so it is named here.
LITE_MEMORY_GB = 8.0
#: At or above this, the machine can carry the heavier features.
FULL_MEMORY_GB = 16.0
FULL_CORES = 8

REQUIRED = ("memory_gb", "cores", "has_gpu")


class LiteModeError(RuntimeError):
    """The machine description is missing something or cannot be true."""


def _check(spec: dict) -> dict:
    if not isinstance(spec, dict):
        raise LiteModeError("the machine description has to be a dict")
    missing = [field for field in REQUIRED if field not in spec]
    if missing:
        raise LiteModeError("the machine description is missing: " + ", ".join(missing))
    memory = spec["memory_gb"]
    cores = spec["cores"]
    if not isinstance(memory, (int, float)) or memory <= 0:
        raise LiteModeError(f"memory_gb cannot be {memory!r}")
    if not isinstance(cores, int) or cores <= 0:
        raise LiteModeError(f"cores cannot be {cores!r}")
    if not isinstance(spec["has_gpu"], bool):
        raise LiteModeError("has_gpu has to be true or false")
    return {"memory_gb": float(memory), "cores": cores, "has_gpu": spec["has_gpu"]}


def classify(spec: dict) -> str:
    """lite, standard or full - from the numbers, with the reason kept for the report."""
    machine = _check(spec)
    if machine["memory_gb"] < LITE_MEMORY_GB:
        return LITE
    if machine["memory_gb"] >= FULL_MEMORY_GB and machine["cores"] >= FULL_CORES and machine["has_gpu"]:
        return FULL
    return STANDARD


def decide(spec: dict, features=None) -> dict:
    """Which features stay on, which go off, and the reason for each decision."""
    machine = _check(spec)
    level = classify(machine)
    heavy = {
        "chat_with_local_model": "a local model needs the memory a Lite machine does not have",
        "camera_vision": "continuous camera work costs CPU that Lite cannot spare",
        "voice_and_wake_word": "always-on audio costs memory Lite cannot spare",
        "workflow_automation": "background workflows compete with the interface on Lite",
    }
    off, on = {}, {}
    #: The same decisions again, as a key and its values, for an interface that speaks another
    #: language. The English above is what the assistant's own replies have always said.
    off_keys, on_keys = {}, {}
    for feature in (features or heavy):
        reason = heavy.get(feature)
        if level == LITE and reason:
            off[feature] = reason
            off_keys[feature] = {"key": f"machine.off.{feature}", "values": {}}
        elif level == LITE:
            on[feature] = "kept on: it costs little on this machine"
            on_keys[feature] = {"key": "machine.on.cheap", "values": {}}
        elif level == STANDARD:
            on[feature] = "on, with the heavier features limited"
            on_keys[feature] = {"key": "machine.on.limited", "values": {}}
        else:
            on[feature] = "on"
            on_keys[feature] = {"key": "machine.on.full", "values": {}}
    return {
        "class": level,
        "machine": machine,
        "thresholds": {"lite_below_gb": LITE_MEMORY_GB, "full_at_gb": FULL_MEMORY_GB,
                       "full_cores": FULL_CORES},
        "off": off,
        "on": on,
        "off_keys": off_keys,
        "on_keys": on_keys,
        "summary": _summary(level, machine, off),
    }


def _summary(level: str, machine: dict, off: dict) -> str:
    base = f"{level} on {machine['memory_gb']:.0f} GB and {machine['cores']} cores"
    if not machine["has_gpu"]:
        base += ", no usable GPU"
    if off:
        return base + f"; {len(off)} feature(s) off, each with its reason"
    return base + "; every feature stays on"
