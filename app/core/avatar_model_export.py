"""Taking an avatar model out of the app, with the file it was and a record of what it is.

Import has been there and export has not, so a model could come in and never leave. This is the way
out: the bytes exactly as they were stored, a checksum that can be compared against the original,
and a small sidecar that says which profile it came from and when.

It refuses to write over a file. An export that quietly replaced something in the folder the person
chose would be the one thing this project does not do, so the overwrite has to be asked for.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path


class ExportError(RuntimeError):
    """The model cannot be exported, and the reason is the message."""


def checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def export_bytes(data, destination, *, profile_id: str = "", metadata=None,
                 overwrite: bool = False) -> dict:
    """Write the model where it was asked for, and a sidecar saying what it is."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ExportError("there is nothing to export")
    target = Path(destination)
    if target.exists() and not overwrite:
        raise ExportError(f"{target} is already there; an export does not write over a file")
    if target.suffix.lower() != ".vrm":
        target = target.with_suffix(".vrm")
        if target.exists() and not overwrite:
            raise ExportError(f"{target} is already there; an export does not write over a file")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(bytes(data))
    except OSError as exc:
        raise ExportError(f"the model could not be written: {exc}") from exc

    digest = checksum(bytes(data))
    sidecar = target.with_suffix(".json")
    record = {"profile_id": profile_id, "file": target.name, "bytes": len(data),
              "sha256": digest, "exported": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if isinstance(metadata, dict):
        record["stored_metadata"] = metadata
    try:
        sidecar.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    except OSError as exc:
        raise ExportError(f"the model was written but its record was not: {exc}") from exc
    return {"path": str(target), "sidecar": str(sidecar), "bytes": len(data), "sha256": digest}


def export_model(store, profile_id: str, destination, *, overwrite: bool = False) -> dict:
    """Export the model saved for one profile, or say why there is nothing to export."""
    data = store.load(profile_id)
    if not data:
        raise ExportError(f"no model is saved for {profile_id!r}, so there is nothing to export")
    metadata = None
    try:
        metadata = store.metadata(profile_id)
    except Exception:                                     # noqa: BLE001 — the model still exports
        metadata = None
    return export_bytes(data, destination, profile_id=profile_id, metadata=metadata,
                        overwrite=overwrite)
