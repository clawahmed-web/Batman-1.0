"""The update path, kept apart from the install path.

An install lays a payload down for the first time. An update replaces files in an
install that already exists - and that difference is why this is its own module: the
rules are stricter.

* An update never goes backwards. Installing version 1.2 over 1.3 is refused, not
  quietly done, because a downgrade can leave the config and the code disagreeing.
* Every file an update replaces is first copied into ``old/<version>/`` inside the
  install folder. Nothing is deleted, ever - the repository's rule about old versions
  applies to the installer too.
* The update writes a journal (``update-journal.json``) before it copies anything and
  marks it finished afterwards. A journal that says it did not finish tells Repair to
  look at the install, which is why the manifest is still written last.
* If the version is the same, there is nothing to update and the caller is told so
  instead of copying files for no reason.
* The user's own files - settings, memory, keys - are never written over by a
  payload, and before anything is copied they go into
  ``old/<version>/user-data/`` so a rollback keeps them.
* A whole copy of the install as it is now goes into
  ``old/<version>/full-backup/`` before anything is copied. Replaced files alone
  cannot put a version back; the backup can.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from core import install_backup, install_manifest, installer, user_data

JOURNAL_NAME = "update-journal.json"
OLD_FOLDER = "old"


class UpdateError(RuntimeError):
    """The update cannot go ahead; nothing has been changed."""


def _version_key(version: str) -> tuple:
    """A comparable key for versions like 1.2.3 - non-numeric parts sort last."""
    parts = []
    for piece in str(version).replace("-", ".").split("."):
        parts.append((0, int(piece)) if piece.isdigit() else (1, piece))
    return tuple(parts)


def installed_version(target) -> str | None:
    """The version recorded in an install, or None when there is no usable record."""
    target = Path(target)
    try:
        manifest = install_manifest.read(target / install_manifest.MANIFEST_NAME)
    except install_manifest.ManifestError:
        return None
    for item in manifest.get("files", []):
        if item.get("version"):
            return item["version"]
    return None


def plan(target, payload_root, *, version: str) -> dict:
    """What an update would do: which files are new, which are replaced, which stay."""
    target = Path(target)
    current = installed_version(target)
    if current is None:
        raise UpdateError("there is no finished install here; use the installer, not the update path")
    if _version_key(version) < _version_key(current):
        raise UpdateError(f"this install is {current}; an update cannot go back to {version}")
    base = installer.plan(payload_root, target, version=version, upgrade=True)
    manifest = install_manifest.read(target / install_manifest.MANIFEST_NAME)
    existing = {item["path"]: item for item in manifest.get("files", [])}
    new, replaced, unchanged = [], [], []
    user_data.assert_untouched(entry["path"] for entry in base["files"])
    for entry in base["files"]:
        before = existing.get(entry["path"])
        if before is None:
            new.append(entry["path"])
        elif before.get("sha256") != entry["sha256"]:
            replaced.append(entry["path"])
        else:
            unchanged.append(entry["path"])
    return {
        "target": str(target),
        "from_version": current,
        "to_version": version,
        "new": new,
        "replaced": replaced,
        "unchanged": unchanged,
        "files": base["files"],
        "noop": current == version and not new and not replaced,
    }


def apply(update_plan: dict, payload_root) -> dict:
    """Copy the files, keeping a copy of every replaced one under old/<version>/."""
    target = Path(update_plan["target"])
    payload_root = Path(payload_root)
    if update_plan["noop"]:
        return {"target": str(target), "version": update_plan["to_version"], "files_written": 0,
                "kept": [], "user_data": [], "backup": None, "journal": None, "noop": True}
    journal_path = target / JOURNAL_NAME
    journal = {
        "from_version": update_plan["from_version"],
        "to_version": update_plan["to_version"],
        "finished": False,
        "replaced": update_plan["replaced"],
        "new": update_plan["new"],
    }
    journal_path.write_text(json.dumps(journal, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    old_root = target / OLD_FOLDER / str(update_plan["from_version"])
    preserved = user_data.safety_copy(target, old_root / "user-data")
    journal["user_data"] = preserved
    backup = None
    try:
        backup = install_backup.create(target, old_root / "full-backup",
                                       label=f"taken before updating to {update_plan['to_version']}")
    except install_backup.BackupError as exc:
        # A backup that cannot be made stops the update: going forward without one
        # is exactly the state this rule exists to prevent.
        raise UpdateError(f"the update did not start: no backup could be taken ({exc})") from exc
    journal["backup"] = backup["destination"]
    kept = []
    for relative in update_plan["replaced"]:
        source = target / relative
        if not source.is_file():
            continue
        destination = old_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        kept.append(relative)
    result = installer.apply(
        {"target": str(target), "version": update_plan["to_version"], "files": update_plan["files"]},
        payload_root,
    )
    journal["finished"] = True
    journal_path.write_text(json.dumps(journal, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return {
        "target": str(target),
        "version": update_plan["to_version"],
        "files_written": result["files_written"],
        "kept": kept,
        "user_data": preserved,
        "backup": backup["destination"] if backup else None,
        "journal": str(journal_path),
        "noop": False,
    }


def journal_state(target) -> str:
    """``none``, ``finished`` or ``unfinished`` - the last one means Repair should look."""
    path = Path(target) / JOURNAL_NAME
    if not path.is_file():
        return "none"
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "unfinished"
    return "finished" if body.get("finished") else "unfinished"


def update(target, payload_root, *, version: str) -> dict:
    """Plan and apply an update in one call."""
    return apply(plan(target, payload_root, version=version), payload_root)
