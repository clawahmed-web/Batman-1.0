"""Characters the mode's stories are built on, with a fixed identity.

A character is adult by construction: the age is a number on the record and it
must be 18 or more, so no scene can quietly drift into an age the plan forbids.
The record also carries the traits, motives, speech style, knowledge limits,
relations and arc the story engine reads. Nothing here is deleted: a character is
archived, and an archived record still loads.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping, Sequence

from core import adult_mode_storage as storage

CHARACTERS_FILE = "characters.json"
ADULT_AGE = 18
MAX_AGE = 120
_SLUG = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


class CharacterError(RuntimeError):
    """The character record is not usable."""


@dataclass(frozen=True)
class Character:
    """One character, as the story engine will read it."""

    id: str
    name: str
    age_years: int
    role: str
    profile_id: str
    traits: Sequence[str]
    motives: Sequence[str]
    speech_style: str
    knowledge_limits: Sequence[str]
    relations: Mapping[str, str]
    arc: str = ""
    archived: bool = False

    def __post_init__(self):
        if not isinstance(self.id, str) or not _SLUG.fullmatch(self.id):
            raise CharacterError("A character needs a short lower-case id")
        if not isinstance(self.name, str) or not self.name.strip():
            raise CharacterError("A character needs a name")
        if not isinstance(self.age_years, int) or isinstance(self.age_years, bool):
            raise CharacterError("A character's age is a number of years")
        if self.age_years < ADULT_AGE:
            raise CharacterError("Every character in this mode is an adult")
        if self.age_years > MAX_AGE:
            raise CharacterError("That age is not usable")
        if not isinstance(self.role, str) or not self.role.strip():
            raise CharacterError("A character needs a role in the story")
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise CharacterError("A character belongs to a profile")
        for field in ("traits", "motives", "knowledge_limits"):
            values = tuple(getattr(self, field) or ())
            if not values or any(not isinstance(item, str) or not item.strip() for item in values):
                raise CharacterError(f"A character needs its {field.replace('_', ' ')}")
            object.__setattr__(self, field, values)
        if not isinstance(self.speech_style, str) or not self.speech_style.strip():
            raise CharacterError("A character needs a speech style")
        relations = dict(self.relations or {})
        if any(not isinstance(key, str) or not key.strip() for key in relations):
            raise CharacterError("Every relation needs the character it points at")
        if any(not isinstance(value, str) or not value.strip() for value in relations.values()):
            raise CharacterError("Every relation needs its kind")
        object.__setattr__(self, "relations", relations)
        if not isinstance(self.arc, str):
            raise CharacterError("A character's arc is written as text")


def characters_path() -> Path:
    return storage.root() / "story" / CHARACTERS_FILE


def _read() -> list[dict]:
    path = characters_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CharacterError("The character file is unreadable") from exc
    if not isinstance(data, dict) or not isinstance(data.get("characters"), list):
        raise CharacterError("The character file is unreadable")
    return data["characters"]


def _write(rows: list[dict]) -> None:
    path = characters_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump({"version": 1, "characters": rows}, stream,
                  ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def save(character: Character) -> Character:
    """Store a character, replacing an earlier version of the same id."""
    storage.require_unlocked("save a character")
    if not isinstance(character, Character):
        raise CharacterError("Only a Character can be saved")
    rows = [row for row in _read() if row.get("id") != character.id]
    rows.append(asdict(character))
    _write(rows)
    return character


def load(character_id: str) -> Character:
    """Read one character back, archived or not."""
    storage.require_unlocked("read a character")
    for row in _read():
        if row.get("id") == character_id:
            known = Character.__dataclass_fields__
            return Character(**{key: value for key, value in row.items() if key in known})
    raise CharacterError("That character is not in this profile")


def characters(include_archived: bool = False) -> list[Character]:
    """The characters a story can use; archived ones stay out unless asked for."""
    storage.require_unlocked("read the characters")
    known = Character.__dataclass_fields__
    rows = [Character(**{k: v for k, v in row.items() if k in known}) for row in _read()]
    rows.sort(key=lambda item: item.name)
    if include_archived:
        return rows
    return [row for row in rows if not row.archived]


def archive(character_id: str) -> Character:
    """Take a character out of use without losing the record."""
    storage.require_unlocked("archive a character")
    rows = _read()
    for row in rows:
        if row.get("id") == character_id:
            row["archived"] = True
            _write(rows)
            known = Character.__dataclass_fields__
            return Character(**{k: v for k, v in row.items() if k in known})
    raise CharacterError("That character is not in this profile")
