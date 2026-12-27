"""Read-only, verified export of one assistant profile's memory store."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path


class MemoryExportError(RuntimeError):
    """The selected assistant memory could not be safely exported."""


def export_memory_file(source, destination) -> dict:
    """Export a complete valid JSON memory file without overwriting anything.

    The source is opened only after rejecting symlink path components. The
    destination is published atomically and exclusively after hash and source
    identity verification. No network or cloud operation is performed.
    """
    source_path = Path(os.path.abspath(Path(source).expanduser()))
    target = Path(os.path.abspath(Path(destination).expanduser()))
    if not target.is_absolute() or target == source_path:
        raise MemoryExportError("Choose a different absolute export destination")

    def reject_symlink_components(path: Path) -> None:
        current = Path(path.anchor)
        for part in path.parts[1:]:
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise MemoryExportError("Could not inspect an export path") from exc
            if stat.S_ISLNK(info.st_mode):
                raise MemoryExportError("Symbolic-link paths are not allowed")

    reject_symlink_components(source_path)
    reject_symlink_components(target)
    try:
        before = source_path.lstat()
    except OSError as exc:
        raise MemoryExportError("Assistant memory source is unavailable") from exc
    if not stat.S_ISREG(before.st_mode):
        raise MemoryExportError("Assistant memory source is not a regular file")
    parent = target.parent
    if not parent.is_dir():
        raise MemoryExportError("Choose an existing destination folder")
    if target.exists() or target.is_symlink():
        raise FileExistsError("Export destination already exists; nothing was overwritten")

    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(source_path, flags)
    except OSError as exc:
        raise MemoryExportError("Could not safely open assistant memory") from exc

    staging = None
    try:
        opened = os.fstat(fd)
        identity = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        if not stat.S_ISREG(opened.st_mode) or (
            opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns
        ) != identity:
            raise MemoryExportError("Assistant memory changed before export")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MemoryExportError("Assistant memory is not valid UTF-8 JSON") from exc
        if not isinstance(payload, dict):
            raise MemoryExportError("Assistant memory root must be a JSON object")

        current = source_path.lstat()
        if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns) != identity:
            raise MemoryExportError("Assistant memory changed during export")

        descriptor, name = tempfile.mkstemp(
            prefix=".batman-memory-export-", suffix=".tmp", dir=parent
        )
        staging = Path(name)
        digest = hashlib.sha256(raw).hexdigest()
        with os.fdopen(descriptor, "wb") as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        if hashlib.sha256(staging.read_bytes()).hexdigest() != digest:
            raise MemoryExportError("Export verification failed")
        try:
            os.link(staging, target)
        except FileExistsError:
            raise FileExistsError("Export destination appeared during export; nothing was overwritten")
        except OSError as exc:
            raise MemoryExportError("Filesystem could not safely publish the export") from exc
        staging.unlink()
        staging = None
        return {
            "source": str(source_path),
            "destination": str(target),
            "bytes": len(raw),
            "sha256": digest,
            "verified": True,
            "local_only": True,
        }
    finally:
        os.close(fd)
        if staging is not None:
            try:
                staging.unlink()
            except OSError:
                pass
