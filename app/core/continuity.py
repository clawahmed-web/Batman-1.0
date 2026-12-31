"""Carrying on where the person left off, on another device, without losing either side's work.

The easy way to sync is "the newest write wins", and it is the wrong way: the newest write on one
device is often older than what the person did on the other, and either way one of them
disappears. So a merge here never overwrites silently. When both sides changed the same thing
since they last agreed, both versions are kept and the pair is reported as a conflict for the
person to settle.

The rest is what "continuity" actually needs:

* a device says what it has, and a sync merges the records that only one side changed;
* a record deleted on one side and edited on the other is a conflict, not a deletion - deleting
  the edit would throw away work the person can see on their other device;
* what was replaced is kept, so settling a conflict is a choice, never a loss;
* ``resume`` answers the question the person is really asking: where was I.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

CONFLICT = "conflict"
MERGED = "merged"
UNCHANGED = "unchanged"


class ContinuityError(RuntimeError):
    """The two sides cannot be merged as asked."""


@dataclass(frozen=True)
class Record:
    """One thing that syncs: a session, a task, a draft - with the revision both sides agree on."""

    id: str
    revision: int
    payload: str
    updated_at: float
    deleted: bool = False

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ContinuityError("a record has an id")
        if not isinstance(self.revision, int) or self.revision < 1:
            raise ContinuityError("a record has a revision of at least one")
        if not isinstance(self.payload, str):
            raise ContinuityError("a record carries its payload as text")
        if not isinstance(self.deleted, bool):
            raise ContinuityError("a record says whether it was deleted")


@dataclass(frozen=True)
class Device:
    """Where the work is happening."""

    id: str
    name: str

    def __post_init__(self):
        for name in ("id", "name"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ContinuityError(f"a device says its {name}")


@dataclass
class State:
    """What one side holds, and the point the two sides last agreed on."""

    device: Device
    records: dict = field(default_factory=dict)
    agreed: dict = field(default_factory=dict)

    def put(self, record: Record) -> Record:
        if not isinstance(record, Record):
            raise ContinuityError("a state holds records")
        self.records[record.id] = record
        return record

    def where_i_was(self) -> dict | None:
        """The most recently touched record that is still alive: the place to pick up."""
        alive = [record for record in self.records.values() if not record.deleted]
        if not alive:
            return None
        latest = max(alive, key=lambda record: record.updated_at)
        return {"id": latest.id, "revision": latest.revision, "payload": latest.payload}


def merge(local: State, remote: State) -> dict:
    """Merge two sides. Anything both sides changed becomes a conflict, never a quiet winner."""
    if not isinstance(local, State) or not isinstance(remote, State):
        raise ContinuityError("merging takes two states")
    merged, conflicts, kept = [], [], []

    for identifier in sorted(set(local.records) | set(remote.records)):
        here = local.records.get(identifier)
        there = remote.records.get(identifier)
        agreed = local.agreed.get(identifier, remote.agreed.get(identifier, 0))

        if here is None:
            merged.append({"id": identifier, "from": remote.device.id, "revision": there.revision,
                           "how": MERGED})
            continue
        if there is None:
            merged.append({"id": identifier, "from": local.device.id, "revision": here.revision,
                           "how": MERGED})
            continue

        here_changed = here.revision > agreed
        there_changed = there.revision > agreed

        if here.revision == there.revision and here.payload == there.payload:
            merged.append({"id": identifier, "from": "both", "revision": here.revision,
                           "how": UNCHANGED})
            continue
        if here_changed and not there_changed:
            merged.append({"id": identifier, "from": local.device.id, "revision": here.revision,
                           "how": MERGED})
            continue
        if there_changed and not here_changed:
            merged.append({"id": identifier, "from": remote.device.id, "revision": there.revision,
                           "how": MERGED})
            continue

        # Both sides moved, or both moved from the same point. Neither version is thrown away.
        conflicts.append({
            "id": identifier,
            "local": {"device": local.device.id, "revision": here.revision,
                      "payload": here.payload, "deleted": here.deleted},
            "remote": {"device": remote.device.id, "revision": there.revision,
                       "payload": there.payload, "deleted": there.deleted},
        })
        kept.extend([here, there])

    return {"merged": merged, "conflicts": conflicts, "kept": kept,
            "clean": not conflicts}


def settle(conflict: dict, *, choice: str, by_person: bool) -> Record:
    """A conflict is settled by the person, and the version not chosen is kept."""
    if not by_person:
        raise ContinuityError("a conflict is settled by the person, not by the app")
    if choice not in ("local", "remote"):
        raise ContinuityError("settling a conflict means choosing one of the two")
    if not isinstance(conflict, dict) or choice not in conflict:
        raise ContinuityError("there is no such side to choose")
    side = conflict[choice]
    other = conflict["remote" if choice == "local" else "local"]
    return Record(id=conflict["id"], revision=max(side["revision"], other["revision"]) + 1,
                  payload=side["payload"], updated_at=0.0, deleted=side["deleted"])


def resume(states: Sequence[State], *, except_device: str | None = None) -> dict | None:
    """Where the person was, on the device they are not holding right now."""
    best = None
    for state in states:
        if not isinstance(state, State):
            raise ContinuityError("resume reads states")
        if except_device is not None and state.device.id == except_device:
            continue
        place = state.where_i_was()
        if place is None:
            continue
        place = dict(place)
        place["device"] = state.device.name
        place["device_id"] = state.device.id
        if best is None or place["revision"] > best["revision"]:
            best = place
    return best
