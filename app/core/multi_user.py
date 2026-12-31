"""More than one person on the same machine, with nothing of one showing up in the other.

The matrix asks for multi-user support. What makes it worth having is not the switch but the wall
behind it: a second person on the same computer must not see the first one's conversations,
settings or memories, and must not be able to reach them by naming them.

So every user owns a folder, everything that belongs to a person is written under their own
folder and nowhere else, and a path is refused unless it is inside the user it claims to belong
to. Switching is a person's action, not something the app does on its own, and removing a user
moves their folder into ``old/`` instead of deleting it.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

USERS_DIR = "users"
CURRENT_FILE = "current-user"
OLD_DIR = "old"
USER_FILE = "user.json"
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")


class UserError(RuntimeError):
    """The user cannot be added, reached or switched to as asked."""


@dataclass(frozen=True)
class User:
    """One person on this machine."""

    id: str
    name: str
    created_at: str = ""

    def __post_init__(self):
        if not isinstance(self.id, str) or not _ID.fullmatch(self.id):
            raise UserError("a user id is short lower-case letters, digits and dashes")
        if not isinstance(self.name, str) or not self.name.strip():
            raise UserError("a user has a name")


@dataclass
class Users:
    """The people on this machine, each with their own folder."""

    root: Path | None = None
    _users: dict = field(default_factory=dict)

    def __post_init__(self):
        self.root = Path(self.root) if self.root is not None else Path(USERS_DIR)
        if self.root.is_dir():
            self._load()

    def _load(self) -> None:
        for folder in sorted(path for path in self.root.iterdir() if path.is_dir()):
            if folder.name == OLD_DIR:
                continue
            meta = folder / USER_FILE
            if not meta.is_file():
                continue
            try:
                data = json.loads(meta.read_text(encoding="utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            try:
                self._users[folder.name] = User(id=folder.name, name=data.get("name", folder.name),
                                                created_at=data.get("created_at", ""))
            except UserError:
                continue

    # -- people ------------------------------------------------------------
    def add(self, user: User) -> User:
        if not isinstance(user, User):
            raise UserError("adding takes a user")
        if user.id in self._users:
            raise UserError("that user is already here")
        folder = self.folder(user.id)
        folder.mkdir(parents=True)
        try:
            os.chmod(folder, 0o700)
        except OSError:
            pass
        meta = {"name": user.name.strip(), "created_at": _now()}
        (folder / USER_FILE).write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        self._users[user.id] = User(id=user.id, name=meta["name"], created_at=meta["created_at"])
        return self._users[user.id]

    def list(self) -> list:
        return [self._users[key] for key in sorted(self._users)]

    def get(self, user_id: str) -> User:
        if user_id not in self._users:
            raise UserError("there is no such user")
        return self._users[user_id]

    def folder(self, user_id: str) -> Path:
        if not isinstance(user_id, str) or not _ID.fullmatch(user_id):
            raise UserError("a user id is short lower-case letters, digits and dashes")
        return self.root / user_id

    def path_for(self, user_id: str, kind: str, name: str = "") -> Path:
        """Where something that belongs to one person goes - and only under their folder."""
        if not isinstance(kind, str) or not _ID.fullmatch(kind):
            raise UserError("a folder name is short lower-case letters, digits and dashes")
        self.get(user_id)
        base = self.folder(user_id) / kind
        base.mkdir(parents=True, exist_ok=True)
        if not name:
            return base
        if not isinstance(name, str) or "/" in name or "\\" in name or name.startswith("."):
            raise UserError("a file name is a name, not a path")
        return base / name

    def assert_owner(self, user_id: str, path) -> Path:
        """Refuse a path that is not inside the folder of the user it claims to belong to."""
        self.get(user_id)
        target = Path(os.path.realpath(path))
        base = Path(os.path.realpath(self.folder(user_id)))
        if target != base and base not in target.parents:
            raise UserError("that file belongs to someone else")
        return Path(path)

    # -- switching ---------------------------------------------------------
    def current(self) -> User | None:
        marker = self.root / CURRENT_FILE
        if not marker.is_file():
            return None
        name = marker.read_text(encoding="utf-8").strip()
        return self._users.get(name)

    def switch(self, user_id: str, *, by_person: bool) -> User:
        if not by_person:
            raise UserError("switching user is the person's action, not the app's")
        user = self.get(user_id)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / CURRENT_FILE).write_text(user.id, encoding="utf-8")
        return user

    def remove(self, user_id: str) -> Path:
        """Take a person off this machine by moving their folder into old/, never by deleting it."""
        self.get(user_id)
        old = self.root / OLD_DIR
        old.mkdir(parents=True, exist_ok=True)
        destination = old / f"{user_id}.{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
        shutil.move(str(self.folder(user_id)), str(destination))
        del self._users[user_id]
        marker = self.root / CURRENT_FILE
        if marker.is_file() and marker.read_text(encoding="utf-8").strip() == user_id:
            marker.unlink()
        return destination

    # -- proving the wall --------------------------------------------------
    def digest(self, user_id: str) -> str:
        """A fingerprint of everything one person has, so a leak across people shows up."""
        self.get(user_id)
        folder = self.folder(user_id)
        digest = hashlib.sha256()
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            digest.update(str(path.relative_to(folder)).replace(os.sep, "/").encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
        return digest.hexdigest()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
