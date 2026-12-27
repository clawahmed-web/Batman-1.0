"""Taking a story out of the mode as a readable file.

An export is written under the mode's own exports folder, only while the mode is
unlocked, and it holds what the session holds: the world, its characters, the
messages in order and the checkpoints. Nothing is removed from the story by
exporting it.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

from core import adult_mode_characters as characters
from core import adult_mode_storage as storage
from core import adult_mode_story as story
from core import adult_mode_world as worlds

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


class ExportError(RuntimeError):
    """The story cannot be exported as asked."""


def _stamp(now: float | None) -> str:
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(now if now is not None else time.time()))


def export_path(session_id: str, *, now: float | None = None) -> Path:
    safe = _SAFE.sub("-", session_id).strip("-") or "session"
    return storage.exports_root() / f"{safe}-{_stamp(now)}.md"


def render(session, story_world, cast) -> str:
    """The story as a readable file, in the order it happened."""
    lines = [
        f"# {story_world.name}",
        "",
        f"- Session: {session.id}",
        f"- Characters: {', '.join(item.name for item in cast)}",
    ]
    if story_world.scene:
        lines.append(f"- Scene: {story_world.scene['location']}")
    lines.append("")
    for message in session.messages:
        who = "You" if message["role"] == "user" else (
            "Narrator" if message["role"] == "narrator" else "Character")
        lines.append(f"**{who}:** {message['text']}")
        lines.append("")
    if session.checkpoints:
        lines.append("## Checkpoints")
        for mark in session.checkpoints:
            lines.append(f"- {mark['label']} (after {mark['at']} messages)")
        lines.append("")
    return "\n".join(lines)


def export(session_id: str, *, now: float | None = None) -> Path:
    """Write one session out, without touching the session itself."""
    storage.require_unlocked("export a story")
    session = story.load(session_id)
    if not session.messages:
        raise ExportError("There is nothing in this session to export yet")
    story_world = worlds.load(session.world_id)
    cast = [characters.load(character_id) for character_id in session.character_ids]
    body = render(session, story_world, cast)
    path = export_path(session.id, now=now)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def exports() -> list[Path]:
    """Everything already exported, newest last."""
    storage.require_unlocked("read the exports")
    root = storage.exports_root()
    if not root.is_dir():
        return []
    return sorted(path for path in root.glob("*.md") if path.is_file())
