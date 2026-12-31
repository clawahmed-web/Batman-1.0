"""Worlds and sessions that can be picked, exported and removed one at a time - and stay apart.

Two things the matrix asks for, and the second is the one that gets forgotten: a world has to be
selectable, exportable and removable on its own, and *one world must not quietly change another*.

The isolation is not a promise in a docstring here, it is checkable: every world owns a folder,
a session belongs to exactly one world, and ``digest`` gives a fingerprint of everything a world
holds. A caller can take the fingerprint before an operation on another world and compare it
after - if it moved, something leaked across.

Removing keeps what it removed: a world or a session is moved into ``old/`` with a timestamp, so
"delete" here means "out of the way", never "gone". A world that still has sessions is not
removed by accident either: that has to be said out loud.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from core import adult_mode_storage as storage
from core import sensitive_action

WORLDS_DIR = "worlds"
SESSIONS_DIR = "sessions"
OLD_DIR = "old"
META_FILE = "world.json"
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


class WorldError(RuntimeError):
    """The world or the session cannot be handled as asked."""


@dataclass(frozen=True)
class Export:
    """What would leave the app, and the agreement that has to come first."""

    payload: dict
    action: sensitive_action.Sensitive

    def sessions(self) -> int:
        return len(self.payload.get("sessions", []))


def _write_private(path: Path, text: str) -> None:
    """Write a file only this account can read.

    A world is private content: the old single worlds.json was written 0600, and moving to a file
    per world must not quietly loosen that. Same mode, same reasoning.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())


class Worlds:
    """The worlds of one profile, each in its own folder."""

    def __init__(self, root=None):
        self.root = Path(root) if root is not None else storage.root() / WORLDS_DIR

    # -- making and listing ------------------------------------------------
    def create(self, world_id: str, name: str) -> dict:
        self._check_id(world_id, "a world id")
        if not isinstance(name, str) or not name.strip():
            raise WorldError("a world has a name")
        folder = self.folder(world_id)
        if folder.exists():
            raise WorldError("that world already exists")
        (folder / SESSIONS_DIR).mkdir(parents=True)
        meta = {"id": world_id, "name": name.strip(), "created_at": _now()}
        (folder / META_FILE).write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return meta

    def list(self) -> list:
        if not self.root.is_dir():
            return []
        found = []
        for folder in sorted(path for path in self.root.iterdir() if path.is_dir()):
            if folder.name == OLD_DIR:
                continue
            meta = self._meta(folder.name)
            found.append({"id": folder.name, "name": meta.get("name", folder.name),
                          "sessions": len(self.sessions(folder.name))})
        return found

    def write_world(self, world_id: str, fields: dict) -> dict:
        """Store one world's fields in its own folder. The folder is the record; there is no index.

        Replacing the same id replaces the fields and keeps the folder - and therefore keeps the
        sessions inside it, which is the difference between editing a world and starting a new one.
        """
        self._check_id(world_id, "a world id")
        if not isinstance(fields, dict):
            raise WorldError("a world is a mapping of fields")
        folder = self.folder(world_id)
        (folder / SESSIONS_DIR).mkdir(parents=True, exist_ok=True)
        meta = self._meta(world_id)
        merged = {**meta, **{key: value for key, value in fields.items() if key != "id"}}
        merged["id"] = world_id
        merged.setdefault("created_at", _now())
        merged["updated_at"] = _now()
        _write_private(folder / META_FILE,
                       json.dumps(merged, ensure_ascii=False, sort_keys=True, indent=2))
        return merged

    def read_world(self, world_id: str) -> dict:
        """Everything the world's folder says about it, or an error when there is no such world."""
        folder = self.folder(world_id)
        if not folder.is_dir():
            raise WorldError("there is no such world")
        meta = self._meta(world_id)
        if not meta:
            raise WorldError("that world has no record in its folder")
        return meta

    def folder(self, world_id: str) -> Path:
        self._check_id(world_id, "a world id")
        return self.root / world_id

    def _meta(self, world_id: str) -> dict:
        path = self.folder(world_id) / META_FILE
        if not path.is_file():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}

    # -- sessions ----------------------------------------------------------
    def put_session(self, world_id: str, session_id: str, data: dict) -> Path:
        """Write a session into exactly one world. A session id is not a way into another."""
        self._check_id(session_id, "a session id")
        if not isinstance(data, dict):
            raise WorldError("a session is a mapping of fields")
        folder = self.folder(world_id)
        if not folder.is_dir():
            raise WorldError("there is no such world")
        target = folder / SESSIONS_DIR / f"{session_id}.json"
        _write_private(target, json.dumps(data, ensure_ascii=False, sort_keys=True))
        return target

    def read_session(self, world_id: str, session_id: str) -> dict:
        self._check_id(session_id, "a session id")
        target = self.folder(world_id) / SESSIONS_DIR / f"{session_id}.json"
        if not target.is_file():
            raise WorldError("that session is not in this world")
        return json.loads(target.read_text(encoding="utf-8"))

    def sessions(self, world_id: str) -> list:
        folder = self.folder(world_id) / SESSIONS_DIR
        if not folder.is_dir():
            return []
        return sorted(path.stem for path in folder.glob("*.json"))

    def delete_session(self, world_id: str, session_id: str) -> Path:
        self._check_id(session_id, "a session id")
        target = self.folder(world_id) / SESSIONS_DIR / f"{session_id}.json"
        if not target.is_file():
            raise WorldError("that session is not in this world")
        return self._keep(target, f"{world_id}-{session_id}")

    # -- removing and exporting --------------------------------------------
    def delete_world(self, world_id: str, *, with_sessions: bool = False) -> Path:
        folder = self.folder(world_id)
        if not folder.is_dir():
            raise WorldError("there is no such world")
        if self.sessions(world_id) and not with_sessions:
            raise WorldError("that world still has sessions; say so if they go with it")
        return self._keep(folder, world_id, folder=True)

    def export_world(self, world_id: str) -> Export:
        meta = self._meta(world_id)
        if not meta:
            raise WorldError("there is no such world")
        sessions = {session: self.read_session(world_id, session)
                    for session in self.sessions(world_id)}
        payload = {"world": meta, "sessions": sessions}
        action = sensitive_action.Sensitive(
            kind=sensitive_action.EXPORT,
            what=f"the world {meta.get('name', world_id)} and {len(sessions)} sessions",
            where="a file the person chooses",
            why="to take this world out of the app on its own",
        )
        return Export(payload=payload, action=action)

    def save(self, exported: Export, *, path, gate, confirmation) -> Path:
        if not isinstance(exported, Export):
            raise WorldError("there is nothing to save")
        gate.spend(confirmation)
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(exported.payload, ensure_ascii=False, sort_keys=True,
                                     indent=2), encoding="utf-8")
        return target

    def _keep(self, path: Path, label: str, *, folder: bool = False) -> Path:
        old = self.root / OLD_DIR
        old.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        destination = old / f"{label}.{stamp}"
        shutil.move(str(path), str(destination))
        return destination

    # -- proving they stay apart -------------------------------------------
    def digest(self, world_id: str) -> str:
        """A fingerprint of everything one world holds, so a leak across worlds shows up."""
        folder = self.folder(world_id)
        if not folder.is_dir():
            raise WorldError("there is no such world")
        digest = hashlib.sha256()
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            digest.update(str(path.relative_to(folder)).replace(os.sep, "/").encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
        return digest.hexdigest()

    def _check_id(self, value, what: str) -> None:
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise WorldError(f"{what} is short lower-case letters, digits and dashes")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
