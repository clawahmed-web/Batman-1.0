"""Seeing and handling the mode's memories, scope by scope, without destroying any of them.

The matrix asks for the memories to be shown, edited, pinned, exported and deleted for every
scope. The important word is *every*: a screen that shows canon and forgets the inference layer
is how an inference quietly becomes a fact, so the view always reports all six layers, including
the ones that are empty.

The rules this module keeps:

* nothing is overwritten. An edit is kept as the person's correction beside the original, which
  stays in the store; a delete takes the memory out of use and out of the view, and leaves the
  row where it is. Both can be undone, because both were kept;
* a pin is not a promotion. Pinning keeps a memory at the top of its scope and out of the way of
  compression; it does not make an inference canon - that still needs ``promote`` with the
  person's approval;
* an edit is the person's. The model cannot correct the person's memory through this door;
* an export is a file leaving the app, so it goes through the confirmation gate: the caller gets
  the payload and the action to confirm, and nothing is written until the gate is spent.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from core import adult_mode_memory as memory
from core import adult_mode_storage as storage
from core import sensitive_action

OVERLAY_FILE = "memory-view.json"


class MemoryViewError(RuntimeError):
    """The memory cannot be shown or changed as asked."""


@dataclass(frozen=True)
class Export:
    """What would leave the app, and the agreement that has to come before it does."""

    payload: dict
    action: sensitive_action.Sensitive

    def count(self) -> int:
        return len(self.payload.get("memories", []))


def overlay_path() -> Path:
    return memory.memory_path().parent / OVERLAY_FILE


def _read_overlay() -> dict:
    path = overlay_path()
    if not path.is_file():
        return {"pins": [], "edits": {}, "deleted": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise MemoryViewError("the memory view file does not read back")
    if not isinstance(data, dict):
        raise MemoryViewError("the memory view file does not read back")
    return {"pins": list(data.get("pins", [])), "edits": dict(data.get("edits", {})),
            "deleted": list(data.get("deleted", []))}


def _write_overlay(data: dict) -> None:
    path = overlay_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def scopes(profile_id: str) -> dict:
    """Every layer, with how many are in it - empty layers included, on purpose."""
    storage.require_unlocked("read the memories")
    rows = memory.items(profile_id=profile_id, include_retired=True)
    out = {}
    for layer in memory.LAYERS:
        here = [row for row in rows if row.layer == layer]
        out[layer] = {"live": sum(1 for row in here if not row.retired),
                      "retired": sum(1 for row in here if row.retired)}
    return out


def view(profile_id: str, *, layer: str | None = None, include_deleted: bool = False) -> list:
    """The memories of one scope, pinned first, with the person's corrections applied."""
    storage.require_unlocked("read the memories")
    if layer is not None and layer not in memory.LAYERS:
        raise MemoryViewError("unknown memory scope")
    overlay = _read_overlay()
    rows = []
    for item in memory.items(profile_id=profile_id, layer=layer, include_retired=True):
        deleted = item.id in overlay["deleted"]
        if deleted and not include_deleted:
            continue
        edit = overlay["edits"].get(item.id)
        rows.append({
            "id": item.id,
            "scope": item.layer,
            "text": edit["text"] if edit else item.text,
            "original": item.text,
            "edited": bool(edit),
            "edited_at": edit["at"] if edit else None,
            "pinned": item.id in overlay["pins"],
            "retired": item.retired,
            "deleted": deleted,
            "source": item.source,
            "confidence": item.confidence,
            "created_at": item.created_at,
        })
    order = {name: index for index, name in enumerate(memory.LAYERS)}
    rows.sort(key=lambda row: (not row["pinned"], order.get(row["scope"], 99),
                               row["created_at"]))
    return rows


def pin(item_id: str, *, profile_id: str, on: bool = True) -> dict:
    """Keep a memory at the top of its scope. A pin is not a promotion."""
    _require(profile_id, item_id)
    overlay = _read_overlay()
    pins = [value for value in overlay["pins"] if value != item_id]
    if on:
        pins.append(item_id)
    overlay["pins"] = pins
    _write_overlay(overlay)
    return {"id": item_id, "pinned": on}


def edit(item_id: str, *, text: str, profile_id: str, by_person: bool) -> dict:
    """The person's correction, kept beside the original rather than over it."""
    if not by_person:
        raise MemoryViewError("a memory is corrected by the person, not by the app")
    if not isinstance(text, str) or not text.strip():
        raise MemoryViewError("a correction says what the memory should be")
    _require(profile_id, item_id)
    overlay = _read_overlay()
    overlay["edits"][item_id] = {"text": text.strip(),
                                 "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    _write_overlay(overlay)
    return {"id": item_id, "text": text.strip(), "edited": True}


def delete(item_id: str, *, profile_id: str) -> dict:
    """Take a memory out of use and out of the view, and keep the row where it is."""
    _require(profile_id, item_id)
    memory.retire(item_id, profile_id=profile_id)
    overlay = _read_overlay()
    if item_id not in overlay["deleted"]:
        overlay["deleted"].append(item_id)
    _write_overlay(overlay)
    return {"id": item_id, "deleted": True, "recoverable": True}


def restore(item_id: str, *, profile_id: str) -> dict:
    """Put back a memory that was deleted from the view."""
    _require(profile_id, item_id)
    overlay = _read_overlay()
    overlay["deleted"] = [value for value in overlay["deleted"] if value != item_id]
    _write_overlay(overlay)
    return {"id": item_id, "deleted": False}


def promote(item_id: str, *, profile_id: str, approved_by_user: bool) -> dict:
    """An inference becomes canon only with the person's approval, never by a pin."""
    if not approved_by_user:
        raise MemoryViewError("an inference does not become canon without the person's approval")
    _require(profile_id, item_id)
    item = memory.promote(item_id, approved_by_user=True, profile_id=profile_id)
    return {"id": item.id, "scope": item.layer}


def export(profile_id: str, *, layer: str | None = None) -> Export:
    """Prepare what would leave the app, and the agreement that has to come first."""
    rows = view(profile_id, layer=layer)
    payload = {"profile": profile_id, "scope": layer or "every scope",
               "memories": [{"id": row["id"], "scope": row["scope"], "text": row["text"],
                             "pinned": row["pinned"], "source": row["source"]} for row in rows]}
    action = sensitive_action.Sensitive(
        kind=sensitive_action.EXPORT,
        what=f"{len(payload['memories'])} memories",
        where="a file the person chooses",
        why=f"to take the memories of {payload['scope']} out of the app",
    )
    return Export(payload=payload, action=action)


def save(exported: Export, *, path, gate, confirmation) -> Path:
    """Write the export, but only once the person's agreement has been spent on it."""
    if not isinstance(exported, Export):
        raise MemoryViewError("there is nothing to save")
    gate.spend(confirmation)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(exported.payload, ensure_ascii=False, sort_keys=True, indent=2),
                      encoding="utf-8")
    return target


def _require(profile_id: str, item_id: str) -> None:
    storage.require_unlocked("change a memory")
    for item in memory.items(profile_id=profile_id, include_retired=True):
        if item.id == item_id:
            return
    raise MemoryViewError("that memory is not in this profile")
