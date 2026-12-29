"""Back up an install, check the backup, and put it back - without losing anything.

An update keeps the files it replaces under ``old/<version>/``. That is enough to
see what changed and not enough to go back: a version is more than the files the
next one happened to overwrite. A rollback needs a whole copy, taken before the
change, and it needs to know that copy is still intact when it is used.

The rules here:

* a backup is a copy of everything the install owns - the payload files the
  manifest names, the manifest itself, and the user's own settings, memory and
  keys - plus a ``backup.json`` recording every file with its size and SHA-256;
* a backup is never written over another one: an existing snapshot in the
  destination is refused, so the second call cannot quietly replace the first;
* a restore checks the backup before it touches the install, and refuses a
  backup that is missing a file or whose bytes changed;
* a restore first snapshots the install as it is now, into
  ``old/<version>/pre-restore``, so the state being replaced is kept too;
* nothing is deleted, here or anywhere else in this project.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from core import install_manifest, user_data

SNAPSHOT_NAME = "backup.json"
SNAPSHOT_VERSION = 1
OLD_FOLDER = "old"


class BackupError(RuntimeError):
    """The backup cannot be made, or cannot be trusted to restore from."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _install_version(target: Path) -> str | None:
    try:
        manifest = install_manifest.read(target / install_manifest.MANIFEST_NAME)
    except install_manifest.ManifestError:
        return None
    for item in manifest.get("files", []):
        if item.get("version"):
            return item["version"]
    return None


def owned_files(target) -> list[str]:
    """Every file a backup covers: the payload the manifest names, the manifest, user data."""
    target = Path(target)
    manifest = install_manifest.read(target / install_manifest.MANIFEST_NAME)
    found = [item["path"] for item in manifest.get("files", [])]
    found.append(install_manifest.MANIFEST_NAME)
    found.extend(user_data.files(target))
    # Sorted and de-duplicated: a payload file inside a user folder is still one file.
    return sorted(set(found))


def create(target, destination=None, *, label=None) -> dict:
    """Copy everything the install owns into a new snapshot folder."""
    target = Path(target)
    version = _install_version(target)
    if version is None:
        raise BackupError("there is no finished install here to back up")
    if destination is None:
        destination = target / OLD_FOLDER / version / "full-backup"
    destination = Path(destination)
    if (destination / SNAPSHOT_NAME).is_file():
        raise BackupError(f"a backup is already in {destination}; refusing to write over it")

    entries = []
    total = 0
    for relative in owned_files(target):
        source = target / relative
        if not source.is_file():
            continue
        place = destination / relative
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, place)
        size = place.stat().st_size
        total += size
        entries.append({"path": relative, "size": size,
                        "sha256": install_manifest.file_digest(place)})
    if not entries:
        raise BackupError("the install has no files to back up")

    body = {
        "snapshot_version": SNAPSHOT_VERSION,
        "version": version,
        "created": _now(),
        "label": label,
        "source": str(target),
        "files": entries,
        "total_bytes": total,
    }
    (destination / SNAPSHOT_NAME).write_text(
        json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"destination": str(destination), "version": version,
            "files": len(entries), "bytes": total, "snapshot": str(destination / SNAPSHOT_NAME)}


def read(destination) -> dict:
    """The snapshot record, or BackupError when it is unreadable."""
    path = Path(destination) / SNAPSHOT_NAME
    if not path.is_file():
        raise BackupError(f"there is no backup in {destination}")
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError(f"the backup record cannot be read: {exc}") from exc
    if not isinstance(body.get("files"), list) or not body["files"]:
        raise BackupError("the backup record lists no files")
    return body


def verify(destination) -> dict:
    """Check a snapshot against its own record: every file there, every hash the same."""
    destination = Path(destination)
    body = read(destination)
    missing, changed = [], []
    for entry in body["files"]:
        path = destination / entry["path"]
        if not path.is_file():
            missing.append(entry["path"])
            continue
        if install_manifest.file_digest(path) != entry["sha256"]:
            changed.append(entry["path"])
    return {
        "ok": not missing and not changed,
        "version": body.get("version"),
        "files": len(body["files"]),
        "missing": missing,
        "changed": changed,
        "created": body.get("created"),
    }


def restore(destination, target, *, pre_restore: bool = True) -> dict:
    """Put a checked snapshot back into an install, keeping the state it replaces."""
    destination = Path(destination)
    target = Path(target)
    check = verify(destination)
    if not check["ok"]:
        raise BackupError(
            f"the backup cannot be restored: {len(check['missing'])} file(s) missing, "
            f"{len(check['changed'])} changed. Nothing was touched."
        )
    body = read(destination)
    kept = None
    if pre_restore and _install_version(target) is not None:
        current = _install_version(target)
        kept = create(target, target / OLD_FOLDER / str(current) / "pre-restore",
                      label="taken automatically before a restore")

    restored = []
    for entry in body["files"]:
        source = destination / entry["path"]
        place = target / entry["path"]
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, place)
        restored.append(entry["path"])
    return {
        "target": str(target),
        "version": body.get("version"),
        "files_restored": len(restored),
        "pre_restore": kept["destination"] if kept else None,
        "restored": restored,
    }
