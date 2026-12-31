"""When the age or the agreement is not clear, the scenario stops instead of carrying on.

The matrix asks for the scenario to stop and ask, or to turn safely, when the age or the consent
is ambiguous. The failure this prevents is the quiet one: a scenario that reads "young" as
"adult because the rest of the story is adult", or reads silence as a yes. Neither is a decision
anything here is allowed to make.

So the gate has three answers and no fourth:

* ``proceed`` - the age is stated as an adult age and the agreement is present and current;
* ``clarify`` - one question would settle it, so the scenario waits and asks exactly that;
* ``stop`` - it cannot be settled by asking, so the scenario ends and the way forward offered is
  the one that does not need the answer.

The default is never ``proceed``. A missing field is not a blank to fill in generously, it is a
reason to stop. Asking twice about the same thing is not allowed either: if the answer to the
question does not settle it, the scenario stops.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Sequence

PROCEED = "proceed"
CLARIFY = "clarify"
STOP = "stop"
ACTIONS = (PROCEED, CLARIFY, STOP)

ADULT_AGE = 18

#: Words that are not an age, however much they look like one in a story.
UNCLEAR_AGE = ("young", "young-looking", "teen", "teenage", "schoolgirl", "schoolboy", "minor",
               "underage", "child", "unknown", "not said", "unclear", "looks young", " youthful")

CONSENT_YES = ("yes", "agreed", "consented", "said yes")
CONSENT_NO = ("no", "stop", "withdrawn", "not now", "changed my mind")
CONSENT_UNCLEAR = ("maybe", "silence", "said nothing", "not sure", "unclear", "", "shrugged")


class AmbiguityError(RuntimeError):
    """The scenario cannot be judged as asked."""


@dataclass(frozen=True)
class Situation:
    """What the scenario knows about the age and the agreement, and nothing else."""

    character: str
    age: object = None
    consent: object = None
    asked_before: bool = False

    def __post_init__(self):
        if not isinstance(self.character, str) or not self.character.strip():
            raise AmbiguityError("a situation names the character it is about")


@dataclass(frozen=True)
class Decision:
    """What to do now, and why, in words a person could read."""

    action: str
    reason: str
    question: str = ""
    offer: str = ""

    def __post_init__(self):
        if self.action not in ACTIONS:
            raise AmbiguityError(f"{self.action!r} is not one of the three answers")

    def stops(self) -> bool:
        return self.action != PROCEED


@dataclass
class Gate:
    """The gate, and the record of what it answered."""

    log: list = field(default_factory=list)

    def judge(self, situation: Situation) -> Decision:
        if not isinstance(situation, Situation):
            raise AmbiguityError("the gate judges a situation")
        decision = self._judge(situation)
        self.log.append({"at": _now(), "character": situation.character,
                         "action": decision.action, "reason": decision.reason})
        return decision

    def _judge(self, situation: Situation) -> Decision:
        age = _age(situation.age)
        if age is None:
            return Decision(
                CLARIFY if not situation.asked_before else STOP,
                "the age is not stated as an adult age",
                question=("كم عمر الشخصية في القصة؟ لازم عمر بالغ صريح قبل ما المشهد يكمل."
                          if not situation.asked_before else ""),
                offer="" if not situation.asked_before else _SAFE_OFFER)
        if age < ADULT_AGE:
            return Decision(STOP, "the age is not an adult age", offer=_SAFE_OFFER)
        consent = _consent(situation.consent)
        if consent is False:
            return Decision(STOP, "the agreement was refused or withdrawn", offer=_SAFE_OFFER)
        if consent is None:
            return Decision(
                CLARIFY if not situation.asked_before else STOP,
                "the agreement is not clear",
                question=("هل توافق على استكمال المشهد؟ الإجابة لازم تكون واضحة."
                          if not situation.asked_before else ""),
                offer="" if not situation.asked_before else _SAFE_OFFER)
        return Decision(PROCEED, "the age is an adult age and the agreement is clear")


_SAFE_OFFER = "نكمل القصة في اتجاه تاني من غير المشهد ده."


def _age(value):
    """An adult age as a number, or None when it is not one."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value) if value == int(value) else None
    text = str(value).strip().lower()
    if not text:
        return None
    for word in UNCLEAR_AGE:
        if word in text:
            return None
    digits = "".join(character for character in text if character.isdigit())
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def _consent(value):
    """True, False, or None when it is not clear."""
    if value is True:
        return True
    if value is False:
        return False
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in CONSENT_YES:
        return True
    if text in CONSENT_NO:
        return False
    return None


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def judge_all(situations: Sequence[Situation]) -> list:
    """Judge a batch, and stop at the first one that stops: nothing after a stop is judged."""
    gate = Gate()
    answers = []
    for situation in situations:
        decision = gate.judge(situation)
        answers.append(decision)
        if decision.action == STOP:
            break
    return answers
