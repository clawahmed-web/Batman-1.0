"""Six memory layers, each with where it came from and how sure it is.

The layers keep a story's facts apart: what the owner wrote (canon), what a
character knows, what the world states, what happened in this session, what the
current scene shows, and what the model guessed. An inference never becomes canon
by itself: promotion needs the user's explicit approval, and nothing is deleted,
only retired.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from core import adult_mode_storage as storage

MEMORY_FILE = "memory.json"
LAYERS = ("canon", "character", "world", "session", "scene", "inference")
_SLUG = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


class MemoryError(RuntimeError):
    """The memory item is not usable."""


@dataclass(frozen=True)
class MemoryItem:
    """One fact, with the layer it belongs to and where it came from."""

    id: str
    layer: str
    text: str
    source: str
    profile_id: str
    created_at: float
    confidence: float = 1.0
    promoted: bool = False
    retired: bool = False

    def __post_init__(self):
        if not isinstance(self.id, str) or not _SLUG.fullmatch(self.id):
            raise MemoryError("A memory needs a short lower-case id")
        if self.layer not in LAYERS:
            raise MemoryError("Unknown memory layer")
        for field in ("text", "source", "profile_id"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise MemoryError(f"A memory needs its {field}")
        if not isinstance(self.created_at, (int, float)) or self.created_at <= 0:
            raise MemoryError("A memory needs the time it was written")
        if not isinstance(self.confidence, (int, float)) or not 0.0 <= self.confidence <= 1.0:
            raise MemoryError("Confidence is a number between 0 and 1")


def memory_path() -> Path:
    return storage.root() / "story" / MEMORY_FILE


def _read() -> list[dict]:
    path = memory_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MemoryError("The memory file is unreadable") from exc
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise MemoryError("The memory file is unreadable")
    return data["items"]


def _write(rows: list[dict]) -> None:
    path = memory_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump({"version": 1, "items": rows}, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def add(item: MemoryItem) -> MemoryItem:
    """Keep one fact in its layer. Nothing is promoted here."""
    storage.require_unlocked("write a memory")
    if not isinstance(item, MemoryItem):
        raise MemoryError("Only a MemoryItem can be written")
    rows = _read()
    if any(row.get("id") == item.id for row in rows):
        raise MemoryError("That memory id is already used")
    rows.append(asdict(item))
    _write(rows)
    return item


def items(*, profile_id: str, layer: str | None = None, include_retired: bool = False) -> list[MemoryItem]:
    """The memories of one profile, optionally one layer."""
    storage.require_unlocked("read the memories")
    if layer is not None and layer not in LAYERS:
        raise MemoryError("Unknown memory layer")
    known = MemoryItem.__dataclass_fields__
    found = []
    for row in _read():
        if row.get("profile_id") != profile_id:
            continue
        if layer is not None and row.get("layer") != layer:
            continue
        item = MemoryItem(**{k: v for k, v in row.items() if k in known})
        if item.retired and not include_retired:
            continue
        found.append(item)
    return found


def promote(item_id: str, *, approved_by_user: bool, profile_id: str) -> MemoryItem:
    """Move a fact into canon, but only with the user's explicit approval."""
    storage.require_unlocked("promote a memory")
    if not approved_by_user:
        raise MemoryError("An inference does not become canon without the user's approval")
    rows = _read()
    for row in rows:
        if row.get("id") == item_id and row.get("profile_id") == profile_id:
            if row.get("layer") == "canon":
                raise MemoryError("That fact is canon already")
            row["layer"] = "canon"
            row["promoted"] = True
            _write(rows)
            known = MemoryItem.__dataclass_fields__
            return MemoryItem(**{k: v for k, v in row.items() if k in known})
    raise MemoryError("That memory is not in this profile")


def retire(item_id: str, *, profile_id: str) -> MemoryItem:
    """Take a fact out of use without deleting what was written."""
    storage.require_unlocked("retire a memory")
    rows = _read()
    for row in rows:
        if row.get("id") == item_id and row.get("profile_id") == profile_id:
            row["retired"] = True
            _write(rows)
            known = MemoryItem.__dataclass_fields__
            return MemoryItem(**{k: v for k, v in row.items() if k in known})
    raise MemoryError("That memory is not in this profile")
