"""The world a story happens in: places, factions, laws, timeline and scene state.

A world is its own record, so a scene cannot invent a place or a rule mid-story
and have it stick. Like characters, a world is archived rather than deleted, and
its scene state is kept with it.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from core import adult_mode_storage as storage

WORLDS_FILE = "worlds.json"
_SLUG = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


class WorldError(RuntimeError):
    """The world record is not usable."""


def _texts(values, name: str, *, required: bool = True) -> tuple[str, ...]:
    items = tuple(values or ())
    if required and not items:
        raise WorldError(f"A world needs its {name.replace('_', ' ')}")
    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise WorldError(f"Every entry in {name.replace('_', ' ')} is written as text")
    return items


@dataclass(frozen=True)
class World:
    """One world, as a story reads it."""

    id: str
    name: str
    profile_id: str
    locations: Sequence[str]
    factions: Sequence[str] = ()
    laws: Sequence[str] = ()
    timeline: Sequence[Mapping[str, str]] = ()
    scene: Mapping[str, object] = field(default_factory=dict)
    archived: bool = False

    def __post_init__(self):
        if not isinstance(self.id, str) or not _SLUG.fullmatch(self.id):
            raise WorldError("A world needs a short lower-case id")
        if not isinstance(self.name, str) or not self.name.strip():
            raise WorldError("A world needs a name")
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise WorldError("A world belongs to a profile")
        object.__setattr__(self, "locations", _texts(self.locations, "locations"))
        object.__setattr__(self, "factions", _texts(self.factions, "factions", required=False))
        object.__setattr__(self, "laws", _texts(self.laws, "laws"))
        timeline = []
        for entry in self.timeline or ():
            if not isinstance(entry, Mapping):
                raise WorldError("Every timeline entry needs a time and what happened")
            when = entry.get("when")
            what = entry.get("what")
            if not isinstance(when, str) or not when.strip():
                raise WorldError("Every timeline entry needs its time")
            if not isinstance(what, str) or not what.strip():
                raise WorldError("Every timeline entry needs what happened")
            timeline.append({"when": when, "what": what})
        object.__setattr__(self, "timeline", tuple(timeline))
        scene = dict(self.scene or {})
        if scene:
            location = scene.get("location")
            if not isinstance(location, str) or not location.strip():
                raise WorldError("A scene needs the place it happens in")
            if location not in self.locations:
                raise WorldError("A scene cannot happen in a place this world does not have")
            present = tuple(scene.get("present") or ())
            if any(not isinstance(item, str) or not item.strip() for item in present):
                raise WorldError("Everyone in the scene is written as a name")
            scene = {"location": location, "present": present, "goal": str(scene.get("goal") or "")}
        object.__setattr__(self, "scene", scene)


def worlds_path() -> Path:
    """Where the old single-file world list lived. Read once, to move it, and never written again."""
    return storage.root() / "story" / WORLDS_FILE


def _store():
    """The one world store: a folder per world (core.world_sessions)."""
    from core import world_sessions
    return world_sessions.Worlds()


def _migrate_once() -> None:
    """Move the old worlds.json into a folder per world, then put the file where old files go.

    Ahmed's decision of 31 Dec: one store, a file per world, because separate files travel and get
    backed up. Nothing is deleted - the single file is moved whole into old/worlds/ after its worlds
    have been written out, and this runs only when that file is still there.
    """
    path = worlds_path()
    if not path.is_file():
        return
    store = _store()
    try:
        rows = _read()
    except WorldError:
        rows = []
    for row in rows:
        world_id = row.get("id")
        if not isinstance(world_id, str) or not _SLUG.fullmatch(world_id):
            continue
        try:
            store.write_world(world_id, {k: v for k, v in row.items() if k != "id"})
        except (OSError, WorldError):
            continue
    destination = storage.root() / "old" / "worlds"
    destination.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    os.replace(path, destination / f"{WORLDS_FILE}.{stamp}")


def _read() -> list[dict]:
    path = worlds_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise WorldError("The world file is unreadable") from exc
    if not isinstance(data, dict) or not isinstance(data.get("worlds"), list):
        raise WorldError("The world file is unreadable")
    return data["worlds"]


def _write(rows: list[dict]) -> None:
    path = worlds_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump({"version": 1, "worlds": rows}, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def save(world: World) -> World:
    """Store a world in its own folder, replacing an earlier version of the same id."""
    storage.require_unlocked("save a world")
    if not isinstance(world, World):
        raise WorldError("Only a World can be saved")
    _migrate_once()
    fields = asdict(world)
    fields.pop("id", None)
    _store().write_world(world.id, fields)
    return world


def load(world_id: str) -> World:
    storage.require_unlocked("read a world")
    _migrate_once()
    try:
        row = _store().read_world(world_id)
    except Exception as exc:                      # noqa: BLE001 — a missing world reads as missing
        raise WorldError("That world is not in this profile") from exc
    known = World.__dataclass_fields__
    return World(**{key: value for key, value in row.items() if key in known})


def worlds(include_archived: bool = False) -> list[World]:
    storage.require_unlocked("read the worlds")
    _migrate_once()
    known = World.__dataclass_fields__
    rows = []
    for entry in _store().list():
        try:
            row = _store().read_world(entry["id"])
        except Exception:                          # noqa: BLE001 — one unreadable folder, not the list
            continue
        rows.append(World(**{k: v for k, v in row.items() if k in known}))
    rows.sort(key=lambda item: item.name)
    if include_archived:
        return rows
    return [row for row in rows if not row.archived]


def archive(world_id: str) -> World:
    """Take a world out of use without losing it: the folder stays, marked archived."""
    storage.require_unlocked("archive a world")
    _migrate_once()
    store = _store()
    try:
        row = store.read_world(world_id)
    except Exception as exc:                      # noqa: BLE001 — a missing world reads as missing
        raise WorldError("That world is not in this profile") from exc
    row["archived"] = True
    store.write_world(world_id, {k: v for k, v in row.items() if k != "id"})
    known = World.__dataclass_fields__
    return World(**{k: v for k, v in row.items() if k in known})


def set_scene(world_id: str, *, location: str, present: Sequence[str] = (), goal: str = "") -> World:
    """Move the story's scene inside a world that already has that place."""
    storage.require_unlocked("change the scene")
    world = load(world_id)
    moved = World(
        id=world.id,
        name=world.name,
        profile_id=world.profile_id,
        locations=world.locations,
        factions=world.factions,
        laws=world.laws,
        timeline=world.timeline,
        scene={"location": location, "present": tuple(present), "goal": goal},
        archived=world.archived,
    )
    return save(moved)
