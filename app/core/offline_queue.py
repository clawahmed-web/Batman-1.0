"""Tasks that wait for the network, so being offline costs time and not work.

The app has to keep working with no internet: the models, the memory and the files are
local, but some tasks are meant to leave the machine - a message, a sync, a report. The
matrix asks for those to be kept and sent later instead of failing.

The rules:

* a queued task is a dict with an id, a kind, a payload and when it was added; nothing
  about it is invented later;
* adding the same key twice does not queue it twice - the second call returns the
  entry that is already there, so a retrying caller cannot flood the queue;
* the queue is one JSON file written atomically, so a crash leaves either the old queue
  or the new one and never half of each;
* ``sync`` sends in the order things were queued, and only when the caller says the
  network is there. Nothing is attempted when it is not;
* a send that fails keeps the task, counts the attempt and records the error. After
  ``max_attempts`` the task is parked: kept and reported, never retried on its own and
  never deleted;
* a task that was sent moves to the history in the same file, with its time - so the
  record of what was sent survives even though the queue no longer holds it.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

QUEUE_VERSION = 1
DEFAULT_MAX_ATTEMPTS = 3


class OfflineQueueError(RuntimeError):
    """The queue file cannot be read or written."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class OfflineQueue:
    """A durable queue of tasks waiting for the network."""

    def __init__(self, path, *, max_attempts: int = DEFAULT_MAX_ATTEMPTS):
        self.path = Path(path)
        self.max_attempts = max(1, int(max_attempts))

    # ---- the file -------------------------------------------------------------

    def _empty(self) -> dict:
        return {"version": QUEUE_VERSION, "waiting": [], "parked": [], "history": []}

    def _load(self) -> dict:
        if not self.path.is_file():
            return self._empty()
        try:
            body = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise OfflineQueueError(f"the queue cannot be read: {exc}") from exc
        if not isinstance(body, dict) or not isinstance(body.get("waiting"), list):
            raise OfflineQueueError("the queue file is not a queue this app knows")
        for key in ("parked", "history"):
            body.setdefault(key, [])
        return body

    def _save(self, body: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
        os.replace(temporary, self.path)

    # ---- what callers use -----------------------------------------------------

    def add(self, task: dict, *, key: str | None = None) -> dict:
        """Queue a task once. The same key twice returns the entry already waiting."""
        if not isinstance(task, dict) or not task:
            raise OfflineQueueError("a queued task has to be a dict with something in it")
        body = self._load()
        if key is not None:
            for entry in body["waiting"] + body["parked"]:
                if entry.get("key") == key:
                    return entry
        entry = {
            "id": task.get("id") or f"task-{uuid.uuid4().hex[:12]}",
            "key": key,
            "kind": task.get("kind") or "task",
            "payload": task.get("payload", {}),
            "added": _now(),
            "attempts": 0,
            "last_error": None,
        }
        body["waiting"].append(entry)
        self._save(body)
        return entry

    def waiting(self) -> list[dict]:
        return list(self._load()["waiting"])

    def parked(self) -> list[dict]:
        return list(self._load()["parked"])

    def history(self) -> list[dict]:
        return list(self._load()["history"])

    def size(self) -> int:
        return len(self._load()["waiting"])

    def sync(self, send, *, is_online=None) -> dict:
        """Send what is waiting, in order, if the network is there.

        ``send`` is called with the task entry and returns anything; an exception means
        the send failed and the task stays. ``is_online`` is asked first, and when it
        says no, nothing is attempted at all.
        """
        if is_online is not None and not is_online():
            return {"online": False, "sent": 0, "failed": 0, "parked": 0,
                    "remaining": self.size(), "skipped": True}
        body = self._load()
        sent = failed = parked_now = 0
        still_waiting = []
        for entry in body["waiting"]:
            try:
                send(entry)
            except Exception as exc:  # a failed send is data, not a crash
                entry["attempts"] = int(entry.get("attempts", 0)) + 1
                entry["last_error"] = f"{type(exc).__name__}: {exc}"
                failed += 1
                if entry["attempts"] >= self.max_attempts:
                    entry["parked_at"] = _now()
                    body["parked"].append(entry)
                    parked_now += 1
                else:
                    still_waiting.append(entry)
                continue
            finished = dict(entry)
            finished["sent_at"] = _now()
            body["history"].append(finished)
            sent += 1
        body["waiting"] = still_waiting
        self._save(body)
        return {"online": True, "sent": sent, "failed": failed, "parked": parked_now,
                "remaining": len(still_waiting), "skipped": False}
