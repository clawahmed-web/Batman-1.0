"""Taking a copy of the app's own state before changing it, and putting it back.

The engine can now change code and run tests, and the matrix asks for backup and rollback
around exactly that. What makes a rollback worth having is that it is checked before it is
used: a snapshot that no longer matches its manifest is not a safe place to return to, and
finding that out after the restore is too late.

The rules:

* a snapshot records every file with its checksum, and the moment it was taken;
* secrets are not copied into a snapshot: a file that holds a key, a password or a
  keystore is skipped and named, because a backup is the easiest place to leak one;
* a snapshot is verified against its manifest before it is used, and a snapshot that does
  not match is refused rather than restored;
* restoring moves what is there now into ``old/`` and then writes the snapshot back, so a
  rollback is itself undoable and nothing is deleted;
* a restore into a folder that is not the one the snapshot was taken from is refused.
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

MANIFEST_NAME = "snapshot.json"
OLD_DIR_NAME = "old"
_SECRET = re.compile(r"(?i)(\.env$|\.pem$|\.key$|\.jks$|\.keystore$|secret|credential|token|password)")


class SnapshotError(RuntimeError):
    """The snapshot cannot be taken, checked or restored as asked."""


@dataclass
class Snapshot:
    """What was copied, from where, and when."""

    id: str
    root: str
    at: str
    files: dict
    skipped: list

    def as_dict(self) -> dict:
        return {"id": self.id, "root": self.root, "at": self.at, "files": self.files,
                "skipped": self.skipped}


def _stamp() -> str:
    """A time with microseconds, so two snapshots taken in the same second still order."""
    seconds = time.time()
    return (time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))
            + f".{int(seconds % 1 * 1_000_000):06d}Z")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create(source, destination, *, snapshot_id: str | None = None) -> Snapshot:
    """Copy the state into a folder of its own, with a manifest of every file."""
    source = Path(source)
    if not source.is_dir():
        raise SnapshotError(f"{source} is not a folder")
    destination = Path(destination)
    if destination.exists() and any(destination.iterdir()):
        raise SnapshotError(f"{destination} already has something in it")
    identifier = snapshot_id or time.strftime("%Y%m%dT%H%M%S", time.gmtime())
    files = {}
    skipped = []
    for path in sorted(source.rglob("*")):
        if not path.is_file() or OLD_DIR_NAME in path.parts:
            continue
        relative = path.relative_to(source).as_posix()
        if _SECRET.search(path.name):
            skipped.append(relative)
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        files[relative] = _sha256(target)
    manifest = Snapshot(id=identifier, root=str(source.resolve()),
                        at=_stamp(),
                        files=files, skipped=skipped)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / MANIFEST_NAME).write_text(
        json.dumps(manifest.as_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    return manifest


def load(snapshot_dir) -> Snapshot:
    path = Path(snapshot_dir) / MANIFEST_NAME
    if not path.is_file():
        raise SnapshotError(f"there is no snapshot in {snapshot_dir}")
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SnapshotError(f"the snapshot manifest cannot be read: {exc}") from exc
    return Snapshot(**body)


def verify(snapshot_dir) -> dict:
    """Check the snapshot against its own manifest before anyone relies on it."""
    folder = Path(snapshot_dir)
    manifest = load(folder)
    missing = []
    changed = []
    for relative, digest in manifest.files.items():
        path = folder / relative
        if not path.is_file():
            missing.append(relative)
        elif _sha256(path) != digest:
            changed.append(relative)
    return {"ok": not missing and not changed, "missing": sorted(missing),
            "changed": sorted(changed), "files": len(manifest.files)}


def restore(snapshot_dir, target=None, *, keep_current: bool = True) -> dict:
    """Put the snapshot back, keeping whatever is there now in ``old/``."""
    folder = Path(snapshot_dir)
    manifest = load(folder)
    report = verify(folder)
    if not report["ok"]:
        raise SnapshotError("the snapshot does not match its manifest, so it is not restored: "
                            + ", ".join((report["missing"] + report["changed"])[:3]))
    target = Path(target or manifest.root)
    if not target.is_dir():
        raise SnapshotError(f"{target} is not a folder")
    if str(target.resolve()) != manifest.root:
        raise SnapshotError("a snapshot is restored to the folder it was taken from")
    moved = []
    if keep_current:
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        keep = folder.parent / OLD_DIR_NAME / f"before-restore-{stamp}"
        keep.mkdir(parents=True, exist_ok=True)
        for relative in manifest.files:
            current = target / relative
            if current.is_file():
                saved = keep / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(current), str(saved))
                moved.append(relative)
    for relative in manifest.files:
        source = folder / relative
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return {"restored": len(manifest.files), "kept": moved, "at": manifest.at}


def list_snapshots(folder) -> list:
    """Every snapshot in a folder, newest first, without opening any of them."""
    base = Path(folder)
    if not base.is_dir():
        return []
    found = []
    for path in sorted(base.iterdir()):
        if (path / MANIFEST_NAME).is_file():
            try:
                found.append(load(path))
            except SnapshotError:
                continue
    return sorted(found, key=lambda item: (item.at, item.id), reverse=True)
