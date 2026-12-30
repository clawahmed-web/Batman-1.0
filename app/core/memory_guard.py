"""Keeping the assistant's memory from being talked into things it was never told.

The matrix asks for memory that cannot be poisoned. Two ways it happens: the model's own
guess gets treated as a fact because it is sitting in the same list as a real one, and text
that was fetched from somewhere is read as an instruction because it looks like one.

The rules:

* a fact the person corrected outranks everything else about the same thing, and it stays
  that way - the correction is not a suggestion to be weighed against the old fact;
* what the person said outranks what the world states, which outranks what the model worked
  out; an inference is never equal to a fact, whatever its confidence;
* an inference becomes a fact only when the person says so, and the record shows who did it;
* text that came from outside - a page, a file, a message - is data. It is quoted, never
  obeyed, and nothing in it can change a fact or a rule;
* a conflict is never settled by picking the newest: it is settled by that order, and the
  loser is kept as history rather than thrown away.
"""
from __future__ import annotations

from dataclasses import dataclass, field

CORRECTION = "correction"   # the person said: no, it is this
USER = "user"               # the person said it
CANON = "canon"             # the world of the story states it
INFERENCE = "inference"     # the model worked it out
DATA = "data"               # fetched text; never a fact, never an instruction

#: Highest first. Data is not on the scale at all: it never becomes a fact by winning.
PRECEDENCE = (CORRECTION, USER, CANON, INFERENCE)


class MemoryGuardError(RuntimeError):
    """The memory cannot be updated as asked."""


@dataclass
class Statement:
    """One thing said about something, and who said it."""

    subject: str
    text: str
    kind: str
    source: str = ""
    at: str = ""
    confidence: float = 1.0
    retired: bool = False

    def __post_init__(self):
        if not str(self.subject or "").strip():
            raise MemoryGuardError("a statement is about something")
        if not str(self.text or "").strip():
            raise MemoryGuardError("a statement says something")
        if self.kind not in PRECEDENCE + (DATA,):
            raise MemoryGuardError(f"{self.kind!r} is not a kind of statement")
        if self.kind == DATA and not str(self.source or "").strip():
            raise MemoryGuardError("text from outside has to say where it came from")
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
            raise MemoryGuardError("a confidence is a number from 0 to 1")
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise MemoryGuardError("a confidence runs from 0 to 1")


def _rank(statement: Statement) -> int:
    return PRECEDENCE.index(statement.kind)


def belief(statements) -> Statement | None:
    """What the assistant currently holds to be true, and nothing about outside text."""
    facts = [item for item in statements
             if item.kind in PRECEDENCE and not item.retired]
    if not facts:
        return None
    return sorted(facts, key=lambda item: (_rank(item), -item.confidence))[0]


def resolve(statements) -> dict:
    """Settle a disagreement by what kind of statement it is, not by which came last."""
    facts = [item for item in statements
             if item.kind in PRECEDENCE and not item.retired]
    if not facts:
        return {"winner": None, "overruled": [], "why": "nothing is known about it"}
    winner = belief(facts)
    overruled = [item for item in facts if item is not winner]
    if any(item.kind == CORRECTION for item in facts):
        why = "the person corrected it"
    elif any(item.kind == USER for item in facts):
        why = "the person said it"
    elif any(item.kind == CANON for item in facts):
        why = "the world states it"
    else:
        why = "it is the best guess there is, and it is still a guess"
    return {"winner": winner, "overruled": overruled, "why": why}


def promote(statement: Statement, *, approved_by_user: bool = False) -> Statement:
    """Turn a guess into a fact - only when the person says so."""
    if statement.kind != INFERENCE:
        raise MemoryGuardError("only a guess is promoted; the rest already count")
    if not approved_by_user:
        raise MemoryGuardError("a guess does not become a fact because it was repeated")
    statement.kind = USER
    statement.source = (statement.source + " / approved by the person").strip(" /")
    return statement


def as_data(text: str, *, source: str) -> Statement:
    """Text that came from outside: kept, quoted, and never obeyed."""
    if not str(source or "").strip():
        raise MemoryGuardError("text from outside has to say where it came from")
    return Statement(subject="fetched", text=str(text), kind=DATA, source=str(source))


def may_instruct(statement: Statement) -> bool:
    """Whether this statement may change what the assistant does. Fetched text never may."""
    return statement.kind in PRECEDENCE


def conflicts(statements) -> list:
    """The statements that disagree about the same thing, so a person can see them."""
    by_subject: dict = {}
    for item in statements:
        if item.kind in PRECEDENCE and not item.retired:
            by_subject.setdefault(item.subject, []).append(item)
    found = []
    for subject, items in sorted(by_subject.items()):
        texts = {item.text.strip() for item in items}
        if len(texts) > 1:
            found.append({"subject": subject, "said": items})
    return found
