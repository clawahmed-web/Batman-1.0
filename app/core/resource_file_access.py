"""P208.88: approval-gated, read-only local file and folder access.

This adapter deliberately exposes no write, delete, move, execute, or launch
operation. It resolves a user/model-proposed path only inside the current
user's home directory, rejects traversal and reparse/symlink components, asks
the OS-resource permission broker for an exact-resource grant, and repeats
identity checks immediately before and after I/O.
"""
from __future__ import annotations

import os
import stat
import ctypes
from pathlib import Path

from core.runtime_identity import runtime_profile_id

MAX_FILE_BYTES = 1024 * 1024
MAX_FOLDER_ENTRIES = 500
MAX_DISPLAY_NAME = 240
_ALLOWED_ROOT = Path.home()


def _normalized_existing_path(path: Path) -> Path:
    """Expand Windows 8.3 aliases without resolving or following reparse points."""
    absolute = Path(os.path.abspath(os.fspath(path)))
    if os.name != "nt":
        return absolute
    get_long = ctypes.windll.kernel32.GetLongPathNameW
    get_long.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32)
    get_long.restype = ctypes.c_uint32
    required = get_long(str(absolute), None, 0)
    if not required:
        raise ResourceAccessError("Windows could not normalize the existing target path")
    buffer = ctypes.create_unicode_buffer(required + 1)
    written = get_long(str(absolute), buffer, len(buffer))
    if not written or written >= len(buffer):
        raise ResourceAccessError("Windows target path normalization failed")
    return Path(buffer.value)


class ResourceAccessError(ValueError):
    """A requested resource cannot be accessed safely."""


def _is_reparse_or_link(info) -> bool:
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = getattr(info, "st_file_attributes", 0)
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attrs & reparse)


def _identity(info) -> tuple[int, int, int, int]:
    return (
        int(getattr(info, "st_dev", 0)),
        int(getattr(info, "st_ino", 0)),
        int(getattr(info, "st_size", 0)),
        int(getattr(info, "st_mtime_ns", int(info.st_mtime * 1_000_000_000))),
    )


def _chain_snapshot(path: Path) -> tuple:
    """Snapshot every existing directory from the trusted root to path."""
    root = _normalized_existing_path(_ALLOWED_ROOT.resolve(strict=True))
    try:
        lexical = _normalized_existing_path(path)
        lexical.relative_to(root)
    except (OSError, ValueError) as exc:
        raise ResourceAccessError("Target is outside the allowed home directory") from exc

    chain = [root]
    relative = lexical.relative_to(root)
    current = root
    for part in relative.parts:
        current = current / part
        chain.append(current)

    snapshot = []
    for index, component in enumerate(chain):
        try:
            info = component.lstat()
        except OSError as exc:
            raise ResourceAccessError("A target path component is unavailable") from exc
        if _is_reparse_or_link(info):
            raise ResourceAccessError("Symbolic links and reparse points are not supported")
        if index < len(chain) - 1 and not stat.S_ISDIR(info.st_mode):
            raise ResourceAccessError("A parent path component is not a directory")
        snapshot.append((os.path.normcase(str(component)), _identity(info)))
    return tuple(snapshot)


def _canonical_target(raw_path: str, expected_kind: str) -> tuple[Path, tuple]:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ResourceAccessError("A specific path is required")
    raw = raw_path.strip()
    # Reject traversal before normalization; do not silently reinterpret it.
    parts = raw.replace("\\", "/").split("/")
    if any(part == ".." for part in parts):
        raise ResourceAccessError("Parent-directory traversal is not allowed")
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = _ALLOWED_ROOT / candidate
    candidate = _normalized_existing_path(candidate)
    try:
        candidate.relative_to(_normalized_existing_path(_ALLOWED_ROOT.resolve(strict=True)))
    except (OSError, ValueError) as exc:
        raise ResourceAccessError("Target is outside the allowed home directory") from exc
    parent = candidate if expected_kind == "folder" else candidate.parent
    snapshot = _chain_snapshot(parent)
    try:
        info = candidate.lstat()
    except OSError as exc:
        raise ResourceAccessError("Target does not exist or cannot be inspected") from exc
    if _is_reparse_or_link(info):
        raise ResourceAccessError("Symbolic links and reparse points are not supported")
    if expected_kind == "file" and not stat.S_ISREG(info.st_mode):
        raise ResourceAccessError("Only regular files can be read")
    if expected_kind == "folder" and not stat.S_ISDIR(info.st_mode):
        raise ResourceAccessError("Only directories can be listed")
    canonical = candidate.resolve(strict=True)
    if canonical != candidate:
        raise ResourceAccessError("Target path is not canonical")
    # Pin the target itself as well as every checked parent. This snapshot is
    # carried across the approval wait and compared again immediately before I/O.
    return candidate, (snapshot, _identity(info))


def _assert_unchanged(path: Path, expected_kind: str, snapshot: tuple) -> os.stat_result:
    parent = path if expected_kind == "folder" else path.parent
    parent_snapshot, target_identity = snapshot
    current = _chain_snapshot(parent)
    if current != parent_snapshot:
        raise ResourceAccessError("Target parent changed during authorization")
    try:
        info = path.lstat()
    except OSError as exc:
        raise ResourceAccessError("Target changed or disappeared") from exc
    if _is_reparse_or_link(info):
        raise ResourceAccessError("Target became a symbolic link or reparse point")
    if _identity(info) != target_identity:
        raise ResourceAccessError("Target identity changed while awaiting authorization")
    if expected_kind == "file" and not stat.S_ISREG(info.st_mode):
        raise ResourceAccessError("Target is no longer a regular file")
    if expected_kind == "folder" and not stat.S_ISDIR(info.st_mode):
        raise ResourceAccessError("Target is no longer a directory")
    return info


def _read_file(path: Path, snapshot: tuple) -> str:
    # Python does not expose a portable Windows OPEN_REPARSE_POINT/no-follow
    # descriptor contract. Until the native handle backend exists, refuse I/O
    # rather than claiming that lstat + open closes the Windows race window.
    if os.name == "nt" and not hasattr(os, "O_NOFOLLOW"):
        raise ResourceAccessError("Windows no-follow file handles are unavailable; read denied safely")
    before = _assert_unchanged(path, "file", snapshot)
    if before.st_size > MAX_FILE_BYTES:
        raise ResourceAccessError("File exceeds the 1 MiB read limit")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise ResourceAccessError("File could not be opened safely") from exc
    try:
        opened = os.fstat(descriptor)
        if (not stat.S_ISREG(opened.st_mode)
                or _identity(opened) != _identity(before)
                or _is_reparse_or_link(path.lstat())
                or _chain_snapshot(path.parent) != snapshot[0]):
            raise ResourceAccessError("File identity changed before reading")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = -1
            payload = stream.read(MAX_FILE_BYTES + 1)
        after = path.lstat()
        if (len(payload) > MAX_FILE_BYTES or _identity(after) != _identity(opened)
                or _chain_snapshot(path.parent) != snapshot[0]):
            raise ResourceAccessError("File changed while being read")
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    return payload.decode("utf-8", errors="replace")


def _list_folder(path: Path, snapshot: tuple) -> str:
    # Directory enumeration is path-based on Windows and cannot be pinned to
    # the validated directory handle with this portable adapter.
    if os.name == "nt":
        raise ResourceAccessError("Windows handle-pinned folder listing is unavailable; listing denied safely")
    _assert_unchanged(path, "folder", snapshot)
    rows = []
    try:
        with os.scandir(path) as entries:
            for index, entry in enumerate(entries):
                if index >= MAX_FOLDER_ENTRIES:
                    rows.append("… listing truncated at 500 entries")
                    break
                name = entry.name[:MAX_DISPLAY_NAME]
                try:
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    rows.append(f"[unavailable] {name}")
                    continue
                if _is_reparse_or_link(info):
                    kind = "link (not followed)"
                elif stat.S_ISDIR(info.st_mode):
                    kind = "folder"
                elif stat.S_ISREG(info.st_mode):
                    kind = f"file · {info.st_size} bytes"
                else:
                    kind = "unsupported item"
                rows.append(f"{kind}: {name}")
    except OSError as exc:
        raise ResourceAccessError("Folder could not be listed safely") from exc
    _assert_unchanged(path, "folder", snapshot)
    return "\n".join(sorted(rows, key=str.casefold)) if rows else "Folder is empty."


def request_file_read(raw_path: str, *, broker=None, report=None,
                      on_cancel=None) -> str:
    """Queue a one-time/exact persistent read request for the trusted profile."""
    from core.resource_permission_requests import default_broker
    selected_broker = broker or default_broker()
    profile_id = runtime_profile_id()
    path, snapshot = _canonical_target(raw_path, "file")
    resource_id = str(path)
    # The broker owns the approval UI and re-checks the grant before invoking run.
    return selected_broker.request(
        profile_id, "file", "read", resource_id,
        "Read a local file", f"Exact target: {resource_id}",
        lambda: _read_file(path, snapshot), report=report, on_cancel=on_cancel,
    )


def request_folder_listing(raw_path: str, *, broker=None, report=None,
                           on_cancel=None) -> str:
    """Queue a one-time/exact persistent listing request for the trusted profile."""
    from core.resource_permission_requests import default_broker
    selected_broker = broker or default_broker()
    profile_id = runtime_profile_id()
    path, snapshot = _canonical_target(raw_path, "folder")
    resource_id = str(path)
    return selected_broker.request(
        profile_id, "folder", "list", resource_id,
        "List a local folder", f"Exact target: {resource_id}",
        lambda: _list_folder(path, snapshot), report=report, on_cancel=on_cancel,
    )
