"""An audit log that says who asked for a thing and who did it - and can prove it wasn't edited.

The matrix asks for an audit log that shows the actor and the executor, not just a
message. A log nobody can tamper with is the other half: an audit trail that can be
edited proves nothing, so this one is a hash chain.

The rules:

* every entry names an ``actor`` (who asked), an ``executor`` (what carried it out),
  an ``action`` and an ``outcome``; an entry missing any of them is refused, not
  written with a blank;
* entries are appended as one JSON object per line, and each carries the SHA-256 of
  the previous line and of itself, so a changed, removed or reordered line is
  detectable from the file alone;
* ``verify`` walks the chain from the start and names the first line that does not
  hold, instead of answering "ok" or "not ok";
* nothing is deleted: ``rotate`` moves the finished file into ``old/`` with a
  timestamp and starts a new one, and the chain records where it came from;
* the file is written append-only and flushed per entry, so a crash loses the entry
  being written and never the ones before it.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

LOG_NAME = "audit-log.jsonl"
OLD_FOLDER = "old"
GENESIS = "0" * 64
REQUIRED = ("actor", "executor", "action", "outcome")


class AuditError(RuntimeError):
    """The entry cannot be written, or the log does not hold together."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _canonical(entry: dict) -> bytes:
    """The bytes a digest is taken over: the entry without its own hash."""
    body = {key: value for key, value in entry.items() if key != "hash"}
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _digest(entry: dict) -> str:
    return hashlib.sha256(_canonical(entry)).hexdigest()


def _last_hash(path: Path) -> str:
    """The hash of the last good line, or GENESIS when the log is new."""
    if not path.is_file():
        return GENESIS
    last = GENESIS
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                last = json.loads(line).get("hash", GENESIS)
            except json.JSONDecodeError:
                # A half-written last line: the chain still ends at the line before it.
                break
    return last


def append(path, *, actor, executor, action, outcome, target=None, details=None) -> dict:
    """Add one entry and return it. A blank required field is refused."""
    values = {"actor": actor, "executor": executor, "action": action, "outcome": outcome}
    for field in REQUIRED:
        if not str(values[field] or "").strip():
            raise AuditError(f"an audit entry needs a {field}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": _now(),
        "actor": str(actor).strip(),
        "executor": str(executor).strip(),
        "action": str(action).strip(),
        "outcome": str(outcome).strip(),
        "target": target,
        "details": details or {},
        "previous": _last_hash(path),
    }
    entry["hash"] = _digest(entry)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return entry


def read(path) -> list[dict]:
    """Every entry, in order. A line that is not JSON stops the read."""
    path = Path(path)
    if not path.is_file():
        return []
    entries = []
    with open(path, "r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise AuditError(f"line {number} is not an entry: {exc}") from exc
    return entries


def verify(path) -> dict:
    """Walk the chain and name the first line that does not hold."""
    path = Path(path)
    if not path.is_file():
        return {"ok": True, "entries": 0, "broken_at": None, "reason": None}
    previous = GENESIS
    count = 0
    with open(path, "r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                return {"ok": False, "entries": count, "broken_at": number,
                        "reason": "the line is not an entry"}
            if entry.get("previous") != previous:
                return {"ok": False, "entries": count, "broken_at": number,
                        "reason": "the previous hash does not match the line before it"}
            if entry.get("hash") != _digest(entry):
                return {"ok": False, "entries": count, "broken_at": number,
                        "reason": "the entry does not match its own hash"}
            for field in REQUIRED:
                if not str(entry.get(field) or "").strip():
                    return {"ok": False, "entries": count, "broken_at": number,
                            "reason": f"the entry has no {field}"}
            previous = entry["hash"]
            count += 1
    return {"ok": True, "entries": count, "broken_at": None, "reason": None}


def rotate(path, *, reason: str = "rotation") -> dict:
    """Move the finished log into old/ and start a new one. Nothing is deleted."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        return {"rotated": False, "reason": "there is nothing to rotate", "kept": None}
    check = verify(path)
    if not check["ok"]:
        raise AuditError(f"the log does not hold together at line {check['broken_at']}: "
                         f"{check['reason']}; refusing to rotate a log that cannot be trusted")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = path.parent / OLD_FOLDER / f"{path.stem}-{stamp}{path.suffix}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    os.replace(path, destination)
    first = append(path, actor="system", executor="audit_log", action="log-rotated",
                   outcome="done", target=str(destination), details={"reason": reason,
                                                                     "entries": check["entries"]})
    return {"rotated": True, "kept": str(destination), "entries": check["entries"], "first": first}
