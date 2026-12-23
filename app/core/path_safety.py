"""Shared no-follow filesystem path checks for BATMAN profile lifecycle code."""
from __future__ import annotations

import os
import stat
from pathlib import Path


def directory_chain_snapshot(path: Path):
    """Capture existing directory ancestors without accepting symlinks.

    Missing suffixes are represented explicitly so a path appearing between
    validation points invalidates the snapshot.
    """
    absolute = Path(os.path.abspath(path))
    chain = [*reversed(absolute.parents), absolute]
    snapshot = []
    for component in chain:
        try:
            info = component.lstat()
        except FileNotFoundError:
            snapshot.append(("missing", os.path.normcase(str(component))))
            break
        except OSError:
            return None
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            return None
        snapshot.append((
            os.path.normcase(str(component)),
            info.st_dev,
            info.st_ino,
        ))
    return tuple(snapshot)


def directory_chain_unchanged(path: Path, expected) -> bool:
    """Return whether the current non-symlink ancestor identities still match."""
    return expected is not None and directory_chain_snapshot(path) == expected


def read_regular_file_no_follow(path: Path, *, max_bytes: int = 1024 * 1024) -> bytes:
    """Read one regular file only after validating its parent chain and identity.

    The descriptor is opened without following a final symlink where the OS
    supports O_NOFOLLOW. Device/inode and parent-chain checks are repeated after
    open and before consuming bytes, preventing a parent swap between lstat and
    open from causing an outside file to be decoded.
    """
    path = Path(path).absolute()
    parent = path.parent
    chain = directory_chain_snapshot(parent)
    if chain is None or not directory_chain_unchanged(parent, chain):
        raise OSError("file parent directory chain is unsafe or changed")
    try:
        before = path.lstat()
    except OSError as exc:
        raise OSError("file metadata is unavailable") from exc
    if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
        raise OSError("file is not a bounded regular file")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_size > max_bytes
            or (before.st_dev and opened.st_dev != before.st_dev)
            or (before.st_ino and opened.st_ino != before.st_ino)
            or not directory_chain_unchanged(parent, chain)
        ):
            raise OSError("file or parent changed before read")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = -1
            data = stream.read(max_bytes + 1)
        if len(data) > max_bytes or not directory_chain_unchanged(parent, chain):
            raise OSError("file or parent changed during read")
        return data
    finally:
        if descriptor >= 0:
            os.close(descriptor)
