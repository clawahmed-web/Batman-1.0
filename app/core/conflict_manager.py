"""When two things say different things, say so instead of picking quietly.

A person's settings, a device's settings and an instruction from an agent all end up describing
the same key. When they disagree, the damage is done by whoever resolves it silently: the person
finds their choice overridden, or an instruction they gave is quietly ignored, and nothing in the
app says it happened.

So the only automatic answers here are the ones with a recorded order behind them: the person
beats a device, a device beats an agent, an agent beats a default, and a newer word from the
person beats an older one from the person. Everything else is left standing as a conflict, both
sides named, for the person to settle. The conflict is a result, not an exception: a caller has
to look at it to get a value.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

PERSON = "person"
DEVICE = "device"
AGENT = "agent"
DEFAULT = "default"
SOURCES = (PERSON, DEVICE, AGENT, DEFAULT)

#: The order that is allowed to settle a disagreement without asking.
PRECEDENCE = {PERSON: 0, DEVICE: 1, AGENT: 2, DEFAULT: 3}


class ConflictError(RuntimeError):
    """The settings cannot be read as asked."""


@dataclass(frozen=True)
class Setting:
    """One value for one key, and where it came from."""

    key: str
    value: object
    source: str
    at: float = 0.0

    def __post_init__(self):
        if not isinstance(self.key, str) or not self.key.strip():
            raise ConflictError("a setting says its key")
        if self.source not in SOURCES:
            raise ConflictError(f"{self.source!r} is not a place a setting comes from")
        if not isinstance(self.at, (int, float)):
            raise ConflictError("a setting says when it was set")


@dataclass(frozen=True)
class Conflict:
    """Two values for one key that the app is not allowed to choose between."""

    key: str
    values: Sequence[Setting]
    why: str

    def describe(self) -> str:
        sides = " / ".join(f"{setting.source}={setting.value!r}" for setting in self.values)
        return f"{self.key}: {sides} — {self.why}"


@dataclass
class Manager:
    """The settings as they were set, and what to do about the ones that disagree."""

    settings: list = field(default_factory=list)

    def set(self, setting: Setting) -> Setting:
        if not isinstance(setting, Setting):
            raise ConflictError("a manager holds settings")
        self.settings.append(setting)
        return setting

    def for_key(self, key: str) -> list:
        return [setting for setting in self.settings if setting.key == key]

    def resolve(self, key: str) -> dict:
        """Answer for one key: a value with its reason, or a conflict for the person."""
        candidates = self.for_key(key)
        if not candidates:
            return {"key": key, "value": None, "conflict": None, "needs_person": False,
                    "why": "nothing is set for this key"}
        if len({_hashable(setting.value) for setting in candidates}) == 1:
            best = min(candidates, key=_rank)
            return {"key": key, "value": best.value, "conflict": None, "needs_person": False,
                    "why": f"everyone agrees; taken from the {best.source}"}

        if len({setting.source for setting in candidates}) == 1:
            newest = max(candidates, key=lambda setting: setting.at)
            return {"key": key, "value": newest.value, "conflict": None, "needs_person": False,
                    "why": f"the {newest.source} changed their mind; the newest word is taken"}

        # Different sources. The order decides - but only if the source that wins the order is
        # also the last to speak. A later word from somewhere else is exactly the quiet override
        # this module exists to stop, so it becomes a conflict instead of a winner.
        best = min(candidates, key=_rank)
        newest = max(candidates, key=lambda setting: setting.at)
        if best.at >= newest.at:
            return {"key": key, "value": best.value, "conflict": None, "needs_person": False,
                    "why": f"the {best.source} spoke last, and the {best.source} comes first "
                           f"in the order"}

        conflict = Conflict(
            key=key, values=tuple(candidates),
            why=f"the {newest.source} changed it after the {best.source} did, "
                f"and the app does not override the {best.source} quietly")
        return {"key": key, "value": None, "conflict": conflict, "needs_person": True,
                "why": conflict.describe()}

    def conflicts(self) -> list:
        keys = sorted({setting.key for setting in self.settings})
        return [answer["conflict"] for answer in (self.resolve(key) for key in keys)
                if answer["conflict"] is not None]

    def settle(self, conflict: Conflict, *, choose: str, by_person: bool) -> Setting:
        """The person picks a side, and the pick is recorded as theirs."""
        if not by_person:
            raise ConflictError("a conflict is settled by the person, not by the app")
        if not isinstance(conflict, Conflict):
            raise ConflictError("there is no conflict to settle")
        for setting in conflict.values:
            if setting.source == choose:
                settled = Setting(key=conflict.key, value=setting.value, source=PERSON,
                                  at=max(item.at for item in conflict.values) + 1)
                self.settings.append(settled)
                return settled
        raise ConflictError("that side is not one of the two")


def _rank(setting: Setting) -> tuple:
    return (PRECEDENCE[setting.source], -setting.at)


def _hashable(value):
    if isinstance(value, (list, tuple, set)):
        return tuple(sorted(str(item) for item in value))
    if isinstance(value, dict):
        return tuple(sorted((str(key), str(item)) for key, item in value.items()))
    return value


def instructions_conflict(instructions: Sequence[str]) -> list:
    """Two instructions that say the opposite thing, named as a pair rather than resolved."""
    pairs = []
    normalised = [(text, str(text).strip().lower()) for text in instructions or ()]
    for index, (left, low_left) in enumerate(normalised):
        for right, low_right in normalised[index + 1:]:
            if not low_left or not low_right:
                continue
            if low_left.replace(" ", "") == low_right.replace(" ", ""):
                continue
            if _opposites(low_left, low_right):
                pairs.append((left, right))
    return pairs


_NEGATIONS = ("do not ", "don't ", "never ", "لا ", "متبعتش ", "متعملش ")
_NEGATION_WORDS = ("do not", "don't", "never", "لا")
_FILLERS = ("always", "please", "دائماً", "دايماً")


def _core(text: str, *, negated: bool) -> str:
    """The instruction with the negation and the filler words taken out.

    This is a small heuristic and it is meant to be: a pair it misses is a pair the app does not
    report, never a pair it resolves the wrong way. English "never X" / "always X" and the Arabic
    negated verb form (متبعتش / متعملش against ابعت / اعمل) are what it knows.
    """
    words = [word for word in str(text).strip().lower().split() if word not in _FILLERS]
    if negated and words and words[0] in _NEGATION_WORDS:
        words = words[1:]
    if not words:
        return ""
    first = words[0]
    if negated:
        if first.startswith("مت"):
            first = first[2:]
        if first.endswith("ش") and len(first) > 2:
            first = first[:-1]
    if first.startswith("ا") and len(first) > 2:
        first = first[1:]
    words[0] = first
    return " ".join(words)


def _opposites(left: str, right: str) -> bool:
    """True when one instruction is the other one with a negation in front of it."""
    for negated, plain in ((right, left), (left, right)):
        if _core(negated, negated=True) and _core(negated, negated=True) == _core(plain,
                                                                                 negated=False):
            stripped = str(negated).strip().lower()
            if any(stripped.startswith(word) for word in _NEGATION_WORDS) or \
                    any(stripped.startswith(word.strip()) for word in _NEGATIONS):
                return True
    return False
