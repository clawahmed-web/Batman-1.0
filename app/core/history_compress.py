"""Compressing a long history without losing what the story has already fixed as true.

A long session has to be folded down or it stops fitting in a model's context. The danger is
that the fold quietly drops a canon fact - something the story established and everything else
now rests on - or keeps it but loses where it came from, so nobody can check it afterwards.

So the fold here is built the other way round: the canon facts are carried over first, each with
the turns that established it, and the prose is what gets shortened. If a canon fact has no turn
to point at, the compression is refused instead of producing a summary that cannot be checked.

Nothing is destroyed. The turns that were folded are written to an archive file first, and the
summary names that file, so a fold can always be undone by reading the original.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence


class CompressionError(RuntimeError):
    """The history cannot be folded without losing something it must keep."""


@dataclass(frozen=True)
class Turn:
    """One turn of the history, and the facts it established."""

    id: str
    speaker: str
    text: str
    facts: Sequence[str] = field(default_factory=tuple)
    at: float = 0.0

    def __post_init__(self):
        for name in ("id", "speaker", "text"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise CompressionError(f"a turn says its {name}")
        facts = tuple(self.facts or ())
        for fact in facts:
            if not isinstance(fact, str) or not fact.strip():
                raise CompressionError("a fact is a name, not a blank")
        object.__setattr__(self, "facts", facts)


@dataclass(frozen=True)
class Summary:
    """What is left after a fold: the recent turns, the folded prose, and the canon facts."""

    kept: Sequence[str]
    folded: Sequence[dict]
    canon: Sequence[dict]
    original_count: int
    archive: str = ""

    def as_dict(self) -> dict:
        return {"kept": list(self.kept), "folded": list(self.folded), "canon": list(self.canon),
                "original_count": self.original_count, "archive": self.archive}

    def mentions(self, fact: str) -> bool:
        return any(entry["fact"] == fact for entry in self.canon)


def _default_fold(turns: Sequence[Turn]) -> str:
    """A fold that invents nothing: who spoke, and how much was said."""
    speakers = {}
    for turn in turns:
        speakers[turn.speaker] = speakers.get(turn.speaker, 0) + 1
    said = ", ".join(f"{name} {count}" for name, count in sorted(speakers.items()))
    return f"{len(turns)} earlier turns ({said})"


def compress(turns: Sequence[Turn], *, canon: dict, keep_recent: int = 10,
             fold: Callable[[Sequence[Turn]], str] | None = None,
             archive_path=None) -> Summary:
    """Fold the older turns, carry the canon facts over with their sources, keep the rest."""
    turns = tuple(turns)
    if not turns:
        raise CompressionError("there is no history to fold")
    if not isinstance(keep_recent, int) or keep_recent < 1:
        raise CompressionError("a fold keeps at least one recent turn")
    if not isinstance(canon, dict):
        raise CompressionError("the canon facts come as a mapping of fact to text")

    seen = {}
    for turn in turns:
        if turn.id in seen:
            raise CompressionError("two turns share an id")
        seen[turn.id] = turn

    recent = turns[-keep_recent:]
    older = turns[: len(turns) - len(recent)]

    carried = []
    for fact in sorted(canon):
        sources = [turn.id for turn in turns if fact in turn.facts]
        if not sources:
            raise CompressionError(
                f"{fact} is canon but no turn established it, so a fold would lose it")
        carried.append({"fact": fact, "text": str(canon[fact]), "sources": sources})

    folded = []
    if older:
        summariser = fold or _default_fold
        prose = summariser(older)
        if not isinstance(prose, str) or not prose.strip():
            raise CompressionError("the fold produced nothing")
        folded.append({"text": prose.strip(), "sources": [turn.id for turn in older]})

    archive = ""
    if archive_path is not None and older:
        archive = str(_archive(older, archive_path))

    return Summary(kept=[turn.id for turn in recent], folded=folded, canon=carried,
                   original_count=len(turns), archive=archive)


def _archive(turns: Sequence[Turn], path) -> Path:
    """Write the folded turns out before they leave the context. Nothing is discarded."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        target = target.with_name(f"{target.stem}.{stamp}{target.suffix}")
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        for turn in turns:
            row = {"id": turn.id, "speaker": turn.speaker, "text": turn.text,
                   "facts": list(turn.facts), "at": turn.at}
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return target


def verify(summary: Summary, turns: Sequence[Turn], *, canon: dict) -> list:
    """Name everything a fold lost or cannot point at, so a bad fold is caught, not trusted."""
    if not isinstance(summary, Summary):
        raise CompressionError("verify takes a summary")
    known = {turn.id: turn for turn in turns}
    problems = []
    for entry in summary.canon:
        if entry["fact"] not in canon:
            problems.append({"why": f"{entry['fact']} is carried but is not canon"})
        for source in entry["sources"]:
            if source not in known:
                problems.append({"why": f"{entry['fact']} points at a turn that is not there"})
    missing = [fact for fact in canon if not summary.mentions(fact)]
    for fact in missing:
        problems.append({"why": f"{fact} is canon and the fold dropped it"})
    for entry in summary.folded:
        if not entry["sources"]:
            problems.append({"why": "a folded passage points at nothing"})
        for source in entry["sources"]:
            if source not in known:
                problems.append({"why": f"a folded passage points at {source}, which is not there"})
    if summary.original_count != len(turns):
        problems.append({"why": "the summary does not account for every turn"})
    kept_and_folded = set(summary.kept)
    for entry in summary.folded:
        kept_and_folded.update(entry["sources"])
    for turn_id in known:
        if turn_id not in kept_and_folded:
            problems.append({"why": f"{turn_id} was dropped without being folded"})
    return problems

# ---------------------------------------------------------------- from a conversation

def turns_from_messages(messages, *, profile_id: str = "") -> list:
    """The turns of a stored conversation, as a fold reads them.

    A stored message is a role and a text; a turn also says who spoke and which facts it settled.
    Nothing here invents a fact: a conversation that was not recorded with facts folds with none,
    and a canon fact without a source turn is refused by `compress` rather than carried blind.
    """
    turns = []
    for index, message in enumerate(messages or ()):
        if isinstance(message, dict):
            role = str(message.get("role") or message.get("speaker") or "user").strip()
            text = str(message.get("content") or message.get("text") or "").strip()
            facts = tuple(message.get("facts") or ())
        else:
            role = str(getattr(message, "role", "user") or "user").strip()
            text = str(getattr(message, "content", "") or "").strip()
            facts = tuple(getattr(message, "facts", ()) or ())
        if not text:
            continue
        turns.append(Turn(id=f"t{index}", speaker=role or "user", text=text, facts=facts))
    return turns
