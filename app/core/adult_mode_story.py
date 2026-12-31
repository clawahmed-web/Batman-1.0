"""Story sessions: isolated, checkpointed, and branched without losing the original.

A session belongs to one profile, one world and its characters. A checkpoint marks
a place in the story; a rewrite does not overwrite the original, it opens a branch
and leaves the first version on disk, so nothing the user wrote is destroyed on an
update.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Sequence

from core import adult_mode_characters as characters
from core import adult_mode_storage as storage
from core import adult_mode_world as worlds

SESSIONS_DIR = "sessions"
MAX_MESSAGES = 5000
_SESSION_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_ROLES = ("user", "character", "narrator")


class StoryError(RuntimeError):
    """The story session cannot be opened or changed as asked."""


@dataclass(frozen=True)
class StorySession:
    """One thread of a story, with its checkpoints and where it came from."""

    id: str
    profile_id: str
    world_id: str
    character_ids: Sequence[str]
    created_at: float
    messages: Sequence[dict] = field(default_factory=tuple)
    checkpoints: Sequence[dict] = field(default_factory=tuple)
    parent: str = ""
    # Which character the person plays. Empty means nobody has said, and the control rule
    # (core.adult_mode_control) cannot be applied without it - so it refuses rather than guesses.
    person_character: str = ""

    def __post_init__(self):
        if not isinstance(self.id, str) or not _SESSION_ID.fullmatch(self.id):
            raise StoryError("A session needs a short lower-case id")
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise StoryError("A session belongs to a profile")
        if not isinstance(self.world_id, str) or not self.world_id.strip():
            raise StoryError("A session happens in a world")
        character_ids = tuple(self.character_ids or ())
        if not character_ids:
            raise StoryError("A session needs at least one character")
        object.__setattr__(self, "character_ids", character_ids)
        messages = tuple(dict(item) for item in (self.messages or ()))
        if len(messages) > MAX_MESSAGES:
            raise StoryError("This session is longer than a session may be")
        for item in messages:
            if item.get("role") not in _ROLES:
                raise StoryError("A message is written by the user, a character or the narrator")
            if not isinstance(item.get("text"), str) or not item["text"].strip():
                raise StoryError("An empty message is not kept")
        object.__setattr__(self, "messages", messages)
        checkpoints = tuple(dict(item) for item in (self.checkpoints or ()))
        for item in checkpoints:
            if not isinstance(item.get("label"), str) or not isinstance(item.get("at"), int):
                raise StoryError("A checkpoint needs a label and its place in the story")
        object.__setattr__(self, "checkpoints", checkpoints)
        person = str(self.person_character or "").strip()
        if person and person not in character_ids:
            raise StoryError("The character the person plays is one of this story's characters")
        object.__setattr__(self, "person_character", person)


def sessions_root() -> Path:
    return storage.root() / "story" / SESSIONS_DIR


def _path(session_id: str) -> Path:
    if not isinstance(session_id, str) or not _SESSION_ID.fullmatch(session_id):
        raise StoryError("That session id is not usable")
    return sessions_root() / f"{session_id}.json"


def _write(session: StorySession) -> StorySession:
    path = _path(session.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(asdict(session), stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    return session


def load(session_id: str) -> StorySession:
    storage.require_unlocked("read a story session")
    path = _path(session_id)
    if not path.is_file():
        raise StoryError("That story session is not here")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StoryError("That story session is unreadable") from exc
    known = StorySession.__dataclass_fields__
    return StorySession(**{key: value for key, value in data.items() if key in known})


def sessions(profile_id: str) -> list[StorySession]:
    """Every session of one profile; another profile's sessions never appear."""
    storage.require_unlocked("read the story sessions")
    found = []
    for path in sorted(sessions_root().glob("*.json")):
        known = StorySession.__dataclass_fields__
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise StoryError("A story session is unreadable") from exc
        session = StorySession(**{k: v for k, v in data.items() if k in known})
        if session.profile_id == profile_id:
            found.append(session)
    return found


def create(*, session_id: str, profile_id: str, world_id: str,
           character_ids: Sequence[str], now: float | None = None) -> StorySession:
    """Open a session only for a world and characters that belong to this profile."""
    storage.require_unlocked("open a story session")
    if _path(session_id).exists():
        raise StoryError("That session id is already used")
    story_world = worlds.load(world_id)
    if story_world.profile_id != profile_id:
        raise StoryError("That world belongs to another profile")
    if story_world.archived:
        raise StoryError("That world is archived")
    for character_id in character_ids:
        character = characters.load(character_id)
        if character.profile_id != profile_id:
            raise StoryError("That character belongs to another profile")
        if character.archived:
            raise StoryError("That character is archived")
    session = StorySession(
        id=session_id,
        profile_id=profile_id,
        world_id=world_id,
        character_ids=tuple(character_ids),
        created_at=float(now if now is not None else time.time()),
    )
    return _write(session)


def set_person_character(session_id: str, character_id: str) -> StorySession:
    """Record which character the person plays, once, and keep it with the session.

    The story engine cannot apply the rule about who may write a turn without knowing whose turn it
    is. Recording it here is what makes that rule enforceable instead of decorative.
    """
    storage.require_unlocked("say which character is the person's")
    session = load(session_id)
    wanted = str(character_id or "").strip()
    if wanted not in session.character_ids:
        raise StoryError("That character is not in this story")
    return _write(StorySession(**{**asdict(session), "person_character": wanted}))


def append(session_id: str, *, role: str, text: str) -> StorySession:
    """Add one message to the session as it stands."""
    session = load(session_id)
    message = {"role": role, "text": text}
    return _write(StorySession(**{**asdict(session), "messages": session.messages + (message,)}))


def checkpoint(session_id: str, label: str) -> StorySession:
    """Mark where the story is, so a rewrite can start from here later."""
    session = load(session_id)
    if not isinstance(label, str) or not label.strip():
        raise StoryError("A checkpoint needs a label")
    mark = {"label": label.strip(), "at": len(session.messages)}
    return _write(StorySession(**{**asdict(session), "checkpoints": session.checkpoints + (mark,)}))


def rewrite(session_id: str, *, checkpoint_label: str, new_session_id: str) -> StorySession:
    """Open a branch from a checkpoint and leave the original exactly as it was."""
    original = load(session_id)
    mark = next((item for item in original.checkpoints if item["label"] == checkpoint_label), None)
    if mark is None:
        raise StoryError("There is no checkpoint with that label")
    if _path(new_session_id).exists():
        raise StoryError("That session id is already used")
    branch = StorySession(
        id=new_session_id,
        profile_id=original.profile_id,
        world_id=original.world_id,
        character_ids=original.character_ids,
        created_at=original.created_at,
        messages=original.messages[: mark["at"]],
        checkpoints=(),
        parent=original.id,
    )
    return _write(branch)
