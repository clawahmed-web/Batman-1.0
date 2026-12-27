"""Repairing the mode's files without losing anything.

A repair looks at what is there, plans only the safe steps, and never deletes: a
broken file is set aside as ``.broken`` and a good copy is taken from the ``.old``
that an update left behind. What cannot be repaired safely is reported, not forced.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from core import adult_mode_storage as storage

FOLDERS = ("", "sessions", "archive", "exports", "story", "models", "keys")
DATA_FILES = (
    "adult_mode.json",
    "adult_mode_verifier.json",
    "adult_mode_recovery.json",
    "models/registry.json",
    "models/consent.json",
    "story/characters.json",
    "story/worlds.json",
    "story/memory.json",
)


class RepairError(RuntimeError):
    """The repair cannot be planned or applied as asked."""


@dataclass
class Inspection:
    """What the mode's folder holds right now."""

    missing_folders: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)
    restorable: list[str] = field(default_factory=list)
    files: int = 0

    @property
    def healthy(self) -> bool:
        return not self.missing_folders and not self.unreadable


def _mode_root() -> Path:
    return storage.root()


def inspect() -> Inspection:
    """Look, without changing anything."""
    root = _mode_root()
    result = Inspection()
    for name in FOLDERS:
        folder = root / name if name else root
        if not folder.is_dir():
            result.missing_folders.append(name or ".")
    for name in DATA_FILES:
        path = root / name
        if not path.is_file():
            continue
        result.files += 1
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result.unreadable.append(name)
            if path.with_name(path.name + ".old").is_file():
                result.restorable.append(name)
    return result


def plan(inspection: Inspection) -> list[dict]:
    """The steps a repair would take, each one described in words."""
    actions = []
    for name in inspection.missing_folders:
        actions.append({"id": "create-folder", "target": name, "safe": True,
                        "what": f"create the {name} folder"})
    for name in inspection.restorable:
        actions.append({"id": "restore-from-backup", "target": name, "safe": True,
                        "what": f"restore {name} from the copy the update kept"})
    for name in inspection.unreadable:
        if name not in inspection.restorable:
            actions.append({"id": "needs-attention", "target": name, "safe": False,
                            "what": f"{name} is unreadable and there is no copy to restore it from"})
    return actions


def apply(actions: list[dict], *, now: float | None = None) -> dict:
    """Carry out the safe steps; refuse the rest and report them."""
    storage.require_unlocked("repair the mode")
    root = _mode_root()
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now if now is not None else time.time()))
    done, refused = [], []
    for action in actions:
        kind = action.get("id")
        target = action.get("target")
        if kind == "create-folder":
            folder = root / target if target not in ("", ".") else root
            folder.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(folder, 0o700)
            except OSError:
                pass
            done.append(action)
        elif kind == "restore-from-backup":
            path = root / target
            backup = path.with_name(path.name + ".old")
            if not backup.is_file():
                refused.append({**action, "why": "the copy is gone"})
                continue
            if path.exists():
                # The broken file is set aside, never deleted.
                path.replace(path.with_name(f"{path.name}.broken-{stamp}"))
            path.write_bytes(backup.read_bytes())
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
            done.append(action)
        else:
            refused.append(action)
    return {"done": done, "refused": refused}


def report(result: dict) -> str:
    """One readable verdict for the log."""
    done = len(result.get("done") or [])
    refused = len(result.get("refused") or [])
    if not refused:
        return f"Repair finished: {done} step(s), nothing refused."
    names = ", ".join(item.get("target", "?") for item in result["refused"])
    return f"Repair finished: {done} step(s) done, {refused} left for you: {names}"
