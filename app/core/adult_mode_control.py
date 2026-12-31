"""Who decides what in a story: the person keeps their own character and the big calls.

Three rows of the matrix live here because they are one question: who is allowed to decide.

* Mixed control. The person runs their own character and every decision that matters; the
  assistant runs the other characters, the world and the pace. The person's character is not
  handed to the assistant to play, and the assistant is not pushed into running the world for
  the person either - the line holds in both directions.
* No narration on the person's behalf. A turn that puts an action, a thought, a decision or a
  line of the person's character on the record is refused unless the person chose it. Colour -
  a gesture, being present, a look - is not a decision, and does not need choosing. The default
  is the strict one: a caller that says nothing about substance is treated as a decision.
* Knowledge limits. A character knows what the story showed it and nothing else. Knowledge
  enters through the world - a scene, being told, seeing it - never because the model happens
  to know it. A turn that has a character use a fact it was never given is refused.

Every refusal and every decision is written to the log, because a story that quietly rewrites
what the person said is the thing this module exists to prevent.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

OWN_CHARACTER = "own_character"
MAJOR_DECISIONS = "major_decisions"
NPCS = "npcs"
WORLD = "world"
PACING = "pacing"
DOMAINS = (OWN_CHARACTER, MAJOR_DECISIONS, NPCS, WORLD, PACING)

USER = "user"
ASSISTANT = "assistant"
PARTIES = (USER, ASSISTANT)

#: The line between the two of them. The person's side is not negotiable.
OWNERSHIP = {
    OWN_CHARACTER: USER,
    MAJOR_DECISIONS: USER,
    NPCS: ASSISTANT,
    WORLD: ASSISTANT,
    PACING: ASSISTANT,
}

SPEECH = "speech"
ACTION = "action"
THOUGHT = "thought"
DECISION = "decision"
KINDS = (SPEECH, ACTION, THOUGHT, DECISION)

#: How a character can come to know something. All three happen inside the world.
SCENE = "scene"
TOLD = "told"
OBSERVED = "observed"
SOURCES = (SCENE, TOLD, OBSERVED)

NARRATION = "narration"
KNOWLEDGE = "knowledge"
CONTROL = "control"


class ControlError(RuntimeError):
    """The turn or the decision cannot be taken as asked."""


@dataclass(frozen=True)
class Review:
    """What came back from looking at one turn: allowed, or refused and why."""

    ok: bool
    code: str = ""
    why: str = ""

    def __bool__(self) -> bool:
        return self.ok


@dataclass(frozen=True)
class Turn:
    """One beat of the story: who is speaking, whose character it is, and what it costs them."""

    speaker: str
    subject: str
    kind: str
    text: str = ""
    chosen_by_user: bool = False
    substantive: bool = True
    facts: Sequence[str] = field(default_factory=tuple)

    def __post_init__(self):
        for name in ("speaker", "subject"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise ControlError(f"a turn says its {name}")
        if self.kind not in KINDS:
            raise ControlError(f"{self.kind!r} is not a kind of turn")
        if not isinstance(self.chosen_by_user, bool):
            raise ControlError("a turn says whether the person chose it")
        if not isinstance(self.substantive, bool):
            raise ControlError("a turn says whether it is substantive")
        if self.kind == DECISION and not self.substantive:
            raise ControlError("a decision is not colour; it is the person's to make")
        facts = tuple(self.facts or ())
        for fact in facts:
            if not isinstance(fact, str) or not fact.strip():
                raise ControlError("a fact is a name, not a blank")
        object.__setattr__(self, "facts", facts)


class Knowledge:
    """What each character has been shown, and how."""

    def __init__(self, log_path=None):
        self.log_path = Path(log_path) if log_path else None
        self._known: dict = {}

    def reveal(self, character: str, fact: str, *, how: str, at: float | None = None) -> dict:
        """Let a character learn something, the way the world would let them."""
        if not isinstance(character, str) or not character.strip():
            raise ControlError("knowledge belongs to a character")
        if not isinstance(fact, str) or not fact.strip():
            raise ControlError("knowledge is a fact, not a blank")
        if how not in SOURCES:
            raise ControlError(
                "knowledge enters from inside the world - a scene, being told, seeing it - "
                "not from the model knowing it")
        entry = {"how": how, "at": float(time.time() if at is None else at)}
        self._known.setdefault(character, {})[fact] = entry
        self._log({"event": "revealed", "character": character, "fact": fact, "how": how})
        return entry

    def knows(self, character: str, fact: str) -> bool:
        return fact in self._known.get(character, {})

    def known(self, character: str) -> tuple:
        return tuple(sorted(self._known.get(character, {})))

    def source_of(self, character: str, fact: str):
        entry = self._known.get(character, {}).get(fact)
        return None if entry is None else dict(entry)

    def forget(self, character: str, fact: str) -> bool:
        bucket = self._known.get(character, {})
        if fact not in bucket:
            return False
        del bucket[fact]
        self._log({"event": "forgot", "character": character, "fact": fact})
        return True

    def _log(self, entry: dict) -> None:
        _append(self.log_path, entry)


class Control:
    """The person's side of a story session, and the assistant's side, kept apart."""

    def __init__(self, user_character: str, *, knowledge=None, log_path=None):
        if not isinstance(user_character, str) or not user_character.strip():
            raise ControlError("a session needs to know which character is the person's")
        self.user_character = user_character
        self.knowledge = knowledge if knowledge is not None else Knowledge()
        self.log_path = Path(log_path) if log_path else None
        self.proposals: dict = {}
        self.decisions: dict = {}

    # -- who owns what -----------------------------------------------------
    def owner(self, domain: str) -> str:
        if domain not in OWNERSHIP:
            raise ControlError(f"{domain!r} is not one of the domains of a session")
        return OWNERSHIP[domain]

    def check(self, domain: str, *, by: str) -> str:
        """Refuse a hand-over in either direction: nobody runs the other one's side."""
        owner = self.owner(domain)
        if by not in PARTIES:
            raise ControlError(f"{by!r} is not one of the two parties")
        if by != owner:
            raise ControlError(f"{domain} belongs to the {owner}, not the {by}")
        return owner

    # -- the decisions that matter -----------------------------------------
    def propose(self, question: str, options: Sequence[str], *, by: str = ASSISTANT) -> dict:
        """Choices can be put in front of the person; picking one is still the person's."""
        if by not in PARTIES:
            raise ControlError(f"{by!r} is not one of the two parties")
        if not isinstance(question, str) or not question.strip():
            raise ControlError("a proposal says what it is about")
        choices = tuple(str(option).strip() for option in (options or ()))
        if not choices or any(not choice for choice in choices):
            raise ControlError("a proposal offers at least one real choice")
        proposal = {"question": question, "options": choices, "at": _now()}
        self.proposals[question] = proposal
        self._log({"event": "proposed", "question": question, "options": list(choices)})
        return proposal

    def decide(self, question: str, choice: str, *, by: str) -> dict:
        """The person makes the call; the assistant cannot make it for them."""
        self.check(MAJOR_DECISIONS, by=by)
        chosen = str(choice or "").strip()
        if not chosen:
            raise ControlError("a decision names what was chosen")
        proposal = self.proposals.get(question)
        if proposal is not None and chosen not in proposal["options"]:
            raise ControlError("that was not one of the choices put in front of the person")
        decision = {"question": question, "choice": chosen, "at": _now()}
        self.decisions[question] = decision
        self._log({"event": "decided", "question": question, "choice": chosen})
        return decision

    # -- one beat of the story ---------------------------------------------
    def review(self, turn: Turn) -> Review:
        """Look at a turn before it is written into the story."""
        if not isinstance(turn, Turn):
            raise ControlError("review takes a turn")
        if turn.subject == self.user_character and turn.substantive and not turn.chosen_by_user:
            review = Review(False, NARRATION,
                            f"the {turn.kind} is {self.user_character}'s, and the person did not "
                            "choose it")
            self._log({"event": "refused", "code": NARRATION, "subject": turn.subject,
                       "kind": turn.kind})
            return review
        if turn.speaker != self.user_character:
            for fact in turn.facts:
                if not self.knowledge.knows(turn.speaker, fact):
                    review = Review(False, KNOWLEDGE,
                                    f"{turn.speaker} was never shown {fact}")
                    self._log({"event": "refused", "code": KNOWLEDGE, "character": turn.speaker,
                               "fact": fact})
                    return review
        return Review(True)

    def enforce(self, turn: Turn) -> Turn:
        """Take the turn, or stop with the reason instead of writing it."""
        review = self.review(turn)
        if not review:
            raise ControlError(review.why)
        return turn

    def _log(self, entry: dict) -> None:
        _append(self.log_path, entry)


def _append(path, entry: dict) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(entry)
    entry.setdefault("at", _now())
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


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
