"""Repair an installed copy from the payload, and touch nothing else.

Repair is deliberately narrow. It reads ``install-manifest.json``, compares the
install against it, and puts back only the files the manifest names that are
missing or whose hash no longer matches - from the payload the user already has.

What it will not do:

* delete anything, for any reason, including files it does not recognise;
* touch ``<config>/``, session databases, or any path the manifest does not name;
* upgrade: a file recorded under another version is reported, not replaced.

If the payload no longer holds a good copy of a file, the action says so and the
report asks for the bundle again, because guessing a replacement is worse than
saying we cannot.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from core import install_manifest

REPORT_NAME = "repair-report.json"

# What one file needs.
LEAVE = "leave"
RESTORE = "restore"
NEED_BUNDLE = "needs-bundle"
REPORT_ONLY = "report-only"


class RepairError(RuntimeError):
    """The install cannot be repaired from what is on disk."""


def inspect(target) -> dict:
    """Read the install and compare it with its manifest.

    ``status`` is one of ``ok``, ``needs-repair``, ``no-manifest`` (an install that
    never finished) or ``bad-manifest`` (the record itself cannot be trusted).
    """
    target = Path(target)
    manifest_path = target / install_manifest.MANIFEST_NAME
    if not target.is_dir():
        raise RepairError(f"there is no install at {target}")
    if not manifest_path.is_file():
        return {
            "target": str(target),
            "status": "no-manifest",
            "manifest": None,
            "report": None,
            "unowned": [],
        }
    try:
        manifest = install_manifest.read(manifest_path)
    except install_manifest.ManifestError as exc:
        return {
            "target": str(target),
            "status": "bad-manifest",
            "manifest": None,
            "report": None,
            "reason": str(exc),
            "unowned": [],
        }
    report = install_manifest.verify(target, manifest)
    healthy = report["counts"][install_manifest.OK] == len(report["entries"])
    return {
        "target": str(target),
        "status": "ok" if healthy else "needs-repair",
        "manifest": manifest,
        "report": report,
        "unowned": install_manifest.unowned(target, manifest),
    }


def plan(inspected: dict, payload_root) -> list[dict]:
    """One action per file that is not healthy, and a note for every other file.

    Nothing is written here. Each action carries ``what``, ``state``, ``action`` and,
    when the payload can supply the file, the size that would be copied.
    """
    if inspected.get("status") in ("no-manifest", "bad-manifest"):
        return [{
            "path": install_manifest.MANIFEST_NAME,
            "state": inspected["status"],
            "action": NEED_BUNDLE,
            "what": "The install record is missing or unreadable; a fresh install is needed, "
                    "and no file will be deleted.",
        }]
    payload_root = Path(payload_root)
    actions = []
    for entry in inspected["report"]["entries"]:
        state = entry["state"]
        if state == install_manifest.OK:
            continue
        if state == install_manifest.VERSION_DIFFERENT:
            actions.append({
                "path": entry["path"],
                "state": state,
                "action": REPORT_ONLY,
                "what": "This file came from another version. Repair does not upgrade; "
                        "install the newer version if that is what you want.",
            })
            continue
        source = payload_root / entry["path"]
        if source.is_file() and install_manifest.file_digest(source) == _expected_hash(inspected, entry["path"]):
            actions.append({
                "path": entry["path"],
                "state": state,
                "action": RESTORE,
                "bytes": source.stat().st_size,
                "what": f"{'Missing' if state == install_manifest.MISSING else 'Damaged'} file "
                        f"will be put back from the payload.",
            })
        else:
            actions.append({
                "path": entry["path"],
                "state": state,
                "action": NEED_BUNDLE,
                "what": "The payload no longer holds a good copy of this file. "
                        "Download the bundle again; nothing was changed.",
            })
    return actions


def _expected_hash(inspected: dict, path: str) -> str | None:
    for item in inspected["manifest"].get("files", []):
        if item["path"] == path:
            return item.get("sha256")
    return None


def apply(inspected: dict, actions: list[dict], payload_root, *, report_dir=None) -> dict:
    """Carry out the restorable actions, verify each copy, and write a report.

    A copy is verified after it lands: if the restored file's hash is not the one in
    the manifest, the copy is reported as failed rather than counted as repaired.
    """
    target = Path(inspected["target"])
    payload_root = Path(payload_root)
    restored, failed, skipped = [], [], []
    for action in actions:
        if action["action"] != RESTORE:
            skipped.append(action)
            continue
        source = payload_root / action["path"]
        destination = target / action["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            shutil.copyfile(source, temporary)
            os.replace(temporary, destination)
        except OSError as exc:
            failed.append({**action, "error": str(exc)})
            continue
        expected = _expected_hash(inspected, action["path"])
        if expected and install_manifest.file_digest(destination) != expected:
            failed.append({**action, "error": "the restored copy does not match the manifest"})
        else:
            restored.append(action)
    body = {
        "target": str(target),
        "restored": [item["path"] for item in restored],
        "failed": failed,
        "not-restored": [{"path": item["path"], "action": item["action"], "what": item["what"]} for item in skipped],
        "unowned": inspected.get("unowned", []),
    }
    folder = Path(report_dir) if report_dir is not None else target
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / REPORT_NAME
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    body["report"] = str(path)
    return body


def repair(target, payload_root, *, report_dir=None) -> dict:
    """Inspect, plan and apply in one call, which is what the Repair button does."""
    inspected = inspect(target)
    actions = plan(inspected, payload_root)
    return apply(inspected, actions, payload_root, report_dir=report_dir)
