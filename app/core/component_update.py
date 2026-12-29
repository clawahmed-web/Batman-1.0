"""Update one component of an install - a module, a plugin, a model - and nothing else.

The whole-payload update replaces the version. A component update replaces one
folder's worth of files, which is what a model download or a plugin pack actually is,
and it is where verification matters most because the bundle arrives on its own:

* the bundle carries ``component.json``: its name, its component, its version, and
  every file with a size and a SHA-256;
* every file is checked against that record before anything is copied, and checked
  again after it is copied, so a bundle that went wrong on the way cannot half-land;
* a bundle file must sit under its own component's folder - the folder is
  canonicalised through the manifest's one map, so ``models/`` and ``model`` cannot
  mean two different things;
* a component never goes backwards: a bundle older than what is installed is
  refused, not quietly applied;
* every file it replaces is copied into ``old/<version>/<component>/`` first;
* files of that component that the bundle does not carry are reported, never
  deleted.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from core import install_manifest

RECORD_NAME = "component.json"
JOURNAL_NAME = "component-journal.json"
OLD_FOLDER = "old"


class ComponentError(RuntimeError):
    """The bundle cannot be trusted, or this component cannot be updated from it."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _version_key(version: str) -> tuple:
    parts = []
    for piece in str(version).replace("-", ".").split("."):
        parts.append((0, int(piece)) if piece.isdigit() else (1, piece))
    return tuple(parts)


def read_bundle(folder) -> dict:
    """The bundle record, checked for shape and for paths that stay in their folder."""
    folder = Path(folder)
    path = folder / RECORD_NAME
    if not path.is_file():
        raise ComponentError(f"there is no {RECORD_NAME} in {folder}")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ComponentError(f"the bundle record cannot be read: {exc}") from exc
    component = record.get("component")
    if component not in install_manifest.COMPONENTS:
        raise ComponentError(f"unknown component: {component!r}")
    if not record.get("version"):
        raise ComponentError("the bundle record has no version")
    files = record.get("files")
    if not isinstance(files, list) or not files:
        raise ComponentError("the bundle record lists no files")
    for entry in files:
        relative = install_manifest._relative(entry.get("path", ""))
        top = relative.split("/", 1)[0]
        if install_manifest.FOLDER_COMPONENTS.get(top, "app") != component:
            raise ComponentError(
                f"{relative} is not part of the {component} component; a bundle only "
                "carries its own folder"
            )
        entry["path"] = relative
        if not isinstance(entry.get("size"), int) or entry["size"] < 0:
            raise ComponentError(f"{relative} has no size in the bundle record")
        if not isinstance(entry.get("sha256"), str) or len(entry["sha256"]) != 64:
            raise ComponentError(f"{relative} has no sha256 in the bundle record")
    record["files"] = files
    return record


def verify_bundle(folder) -> dict:
    """Every file there, the right size, the right bytes."""
    folder = Path(folder)
    record = read_bundle(folder)
    missing, changed = [], []
    for entry in record["files"]:
        path = folder / entry["path"]
        if not path.is_file():
            missing.append(entry["path"])
            continue
        if path.stat().st_size != entry["size"] or install_manifest.file_digest(path) != entry["sha256"]:
            changed.append(entry["path"])
    return {"ok": not missing and not changed, "component": record["component"],
            "version": record["version"], "name": record.get("name"),
            "files": len(record["files"]), "missing": missing, "changed": changed}


def _installed(target: Path, component: str) -> tuple[dict, dict]:
    manifest = install_manifest.read(target / install_manifest.MANIFEST_NAME)
    entries = {entry["path"]: entry for entry in manifest["files"] if entry.get("component") == component}
    return manifest, entries


def plan(target, folder) -> dict:
    """What this bundle would change, after the bundle itself has been verified."""
    target = Path(target)
    check = verify_bundle(folder)
    if not check["ok"]:
        raise ComponentError(
            f"the bundle cannot be trusted: {len(check['missing'])} file(s) missing, "
            f"{len(check['changed'])} changed. Nothing was touched."
        )
    record = read_bundle(folder)
    component = record["component"]
    manifest, installed = _installed(target, component)
    installed_version = None
    for entry in installed.values():
        if entry.get("version"):
            installed_version = entry["version"]
            break
    if installed_version and _version_key(record["version"]) < _version_key(installed_version):
        raise ComponentError(
            f"this install has {component} {installed_version}; a bundle cannot take it "
            f"back to {record['version']}"
        )
    added, replaced, unchanged = [], [], []
    for entry in record["files"]:
        before = installed.get(entry["path"])
        if before is None:
            added.append(entry["path"])
        elif before.get("sha256") != entry["sha256"]:
            replaced.append(entry["path"])
        else:
            unchanged.append(entry["path"])
    carried = {entry["path"] for entry in record["files"]}
    absent = sorted(path for path in installed if path not in carried)
    return {
        "target": str(target),
        "component": component,
        "name": record.get("name"),
        "from_version": installed_version,
        "to_version": record["version"],
        "added": added,
        "replaced": replaced,
        "unchanged": unchanged,
        "absent": absent,
        "files": record["files"],
        "install_version": manifest.get("version"),
    }


def apply(update_plan: dict, folder) -> dict:
    """Copy the bundle in, keeping what it replaces, then record it in the manifest."""
    folder = Path(folder)
    target = Path(update_plan["target"])
    component = update_plan["component"]
    journal_path = target / JOURNAL_NAME
    journal = {
        "component": component,
        "name": update_plan.get("name"),
        "from_version": update_plan["from_version"],
        "to_version": update_plan["to_version"],
        "added": update_plan["added"],
        "replaced": update_plan["replaced"],
        "started": _now(),
        "finished": False,
    }
    journal_path.write_text(json.dumps(journal, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")

    old_root = target / OLD_FOLDER / str(update_plan["from_version"] or "unknown") / component
    kept = []
    for relative in update_plan["replaced"]:
        source = target / relative
        if not source.is_file():
            continue
        place = old_root / relative
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, place)
        kept.append(relative)

    written = []
    for entry in update_plan["files"]:
        source = folder / entry["path"]
        place = target / entry["path"]
        place.parent.mkdir(parents=True, exist_ok=True)
        temporary = place.with_suffix(place.suffix + ".part")
        shutil.copyfile(source, temporary)
        # Check what actually landed, not what was meant to: a copy that went wrong
        # on the way must not be left in place looking finished.
        if temporary.stat().st_size != entry["size"] or install_manifest.file_digest(temporary) != entry["sha256"]:
            temporary.unlink()
            raise ComponentError(f"{entry['path']} did not copy correctly; it was not put in place")
        temporary.replace(place)
        written.append(entry["path"])

    manifest = install_manifest.read(target / install_manifest.MANIFEST_NAME)
    carried = {entry["path"] for entry in update_plan["files"]}
    files = [entry for entry in manifest["files"] if entry["path"] not in carried]
    for entry in update_plan["files"]:
        files.append({
            "path": entry["path"],
            "size": entry["size"],
            "sha256": entry["sha256"],
            "version": update_plan["to_version"],
            "component": component,
        })
    manifest["files"] = sorted(files, key=lambda item: item["path"])
    install_manifest.write(target / install_manifest.MANIFEST_NAME, manifest)

    journal["finished"] = True
    journal["finished_at"] = _now()
    journal_path.write_text(json.dumps(journal, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return {
        "target": str(target),
        "component": component,
        "version": update_plan["to_version"],
        "files_written": len(written),
        "kept": kept,
        "absent": update_plan["absent"],
        "journal": str(journal_path),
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
