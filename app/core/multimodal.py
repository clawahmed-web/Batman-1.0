"""One workspace where text, images, audio and files sit together, and none of them is invented.

The matrix asks for a multi-modal workspace. What goes wrong in one is subtle: a workspace that
lists an image with a description nobody looked at, or a file whose size it guessed, or a search
that says an image matched a word because its file name did. So the rules here are about what the
workspace is allowed to claim.

* An item knows its kind, its size and the digest of its bytes - measured, not guessed. A kind it
  does not handle is refused instead of being filed as "other".
* A preview exists only for what can be read as text. An image gets its size and nothing else:
  there is no invented description, and a missing preview says so.
* Search looks at what is actually known - the text of a text item, the name and the notes the
  person wrote - and says which of those it matched, never that an image "contains" a word.
* Removing keeps: an item goes to ``old/``, never away.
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

TEXT = "text"
IMAGE = "image"
AUDIO = "audio"
FILE = "file"
KINDS = (TEXT, IMAGE, AUDIO, FILE)

OLD_DIR = "old"
MAX_BYTES = 50 * 1024 * 1024
_NAME = re.compile(r"[A-Za-z0-9\u0600-\u06ff][\w\u0600-\u06ff .-]{0,120}")


class WorkspaceError(RuntimeError):
    """The item cannot be filed or found as asked."""


@dataclass(frozen=True)
class Item:
    """One thing in the workspace, with what is actually known about it."""

    name: str
    kind: str
    size_bytes: int
    digest: str
    note: str = ""
    text: str = ""

    def __post_init__(self):
        if not isinstance(self.name, str) or not _NAME.fullmatch(self.name):
            raise WorkspaceError("an item has a plain name")
        if self.kind not in KINDS:
            raise WorkspaceError(f"{self.kind!r} is not a kind this workspace files")
        if not isinstance(self.size_bytes, int) or isinstance(self.size_bytes, bool) \
                or self.size_bytes < 0:
            raise WorkspaceError("an item says how big it is")
        if not isinstance(self.digest, str) or not self.digest:
            raise WorkspaceError("an item carries the digest of its bytes")

    def preview(self) -> str:
        """What can be said about the item without inventing anything."""
        if self.kind == TEXT and self.text.strip():
            return self.text.strip()[:280]
        if self.kind in (IMAGE, AUDIO):
            return f"({self.kind}, {self.size_bytes} bytes — no preview)"
        return f"(file, {self.size_bytes} bytes — no preview)"


@dataclass
class Workspace:
    """The items of one workspace, each filed under its own name."""

    root: Path | None = None
    items: dict = field(default_factory=dict)

    def __post_init__(self):
        self.root = Path(self.root) if self.root is not None else Path("workspace")
        self.root.mkdir(parents=True, exist_ok=True)

    # -- filing ------------------------------------------------------------
    def add(self, name: str, *, kind: str, data: bytes, note: str = "", text: str = "") -> Item:
        if kind not in KINDS:
            raise WorkspaceError(f"{kind!r} is not a kind this workspace files")
        if not isinstance(data, (bytes, bytearray)):
            raise WorkspaceError("an item is filed from its bytes")
        if len(data) > MAX_BYTES:
            raise WorkspaceError("that item is larger than this workspace takes")
        if name in self.items:
            raise WorkspaceError("that name is already used here")
        item = Item(name=name, kind=kind, size_bytes=len(data),
                    digest=hashlib.sha256(bytes(data)).hexdigest(), note=note,
                    text=text if kind == TEXT else "")
        (self.root / name).write_bytes(bytes(data))
        self.items[name] = item
        return item

    def remove(self, name: str) -> Path:
        item = self.get(name)
        old = self.root / OLD_DIR
        old.mkdir(parents=True, exist_ok=True)
        destination = old / f"{name}.{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
        shutil.move(str(self.root / name), str(destination))
        del self.items[name]
        return destination

    def get(self, name: str) -> Item:
        if name not in self.items:
            raise WorkspaceError("there is no such item here")
        return self.items[name]

    # -- looking -----------------------------------------------------------
    def listing(self) -> list:
        return [{"name": item.name, "kind": item.kind, "size_bytes": item.size_bytes,
                 "preview": item.preview()} for item in self.items.values()]

    def search(self, query: str) -> list:
        """Find what is actually written down, and say where the match was."""
        needle = str(query or "").strip().lower()
        if not needle:
            raise WorkspaceError("a search says what it is looking for")
        found = []
        for item in self.items.values():
            where = []
            if needle in item.name.lower():
                where.append("name")
            if item.note and needle in item.note.lower():
                where.append("note")
            if item.kind == TEXT and item.text and needle in item.text.lower():
                where.append("text")
            if where:
                found.append({"name": item.name, "kind": item.kind, "matched": where,
                              "preview": item.preview()})
        return found

    def duplicates(self) -> list:
        """Items whose bytes are the same, so the same thing is not filed twice by accident."""
        seen = {}
        for item in self.items.values():
            seen.setdefault(item.digest, []).append(item.name)
        return [names for names in seen.values() if len(names) > 1]

    def digest(self) -> str:
        """A fingerprint of the whole workspace, for saying it did not change."""
        digest = hashlib.sha256()
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or path.name.endswith(".json"):
                continue
            digest.update(str(path.relative_to(self.root)).replace(os.sep, "/").encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
        return digest.hexdigest()

# ---------------------------------------------------------------- filing a dropped file

_SUFFIX_KINDS = {
    IMAGE: (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic"),
    AUDIO: (".wav", ".mp3", ".ogg", ".m4a", ".flac"),
    TEXT: (".txt", ".md", ".csv", ".json", ".py", ".log"),
}


def kind_of(path) -> str:
    """Which kind a dropped file is, judged by its extension - and never guessed beyond that."""
    suffix = Path(str(path)).suffix.lower()
    for kind, suffixes in _SUFFIX_KINDS.items():
        if suffix in suffixes:
            return kind
    return FILE


def file_into(workspace, path) -> dict:
    """File one dropped file into a workspace, or raise WorkspaceError with the reason."""
    if not isinstance(workspace, Workspace):
        raise WorkspaceError("a file is filed into a workspace")
    source = Path(str(path))
    if not source.is_file():
        raise WorkspaceError("that is not a file")
    data = source.read_bytes()
    kind = kind_of(source)
    text = ""
    if kind == TEXT:
        try:
            text = data.decode("utf-8", "replace")
        except Exception:                              # noqa: BLE001 — unreadable text stays empty
            text = ""
    item = workspace.add(source.name, kind=kind, data=data, text=text)
    return {"name": item.name, "kind": item.kind, "size_bytes": item.size_bytes}
