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


def _open_pinned_directory(path: Path, expected_snapshot: tuple) -> int:
    """Open each directory relative to its pinned parent, never by a full path."""
    if os.name == "nt" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ResourceAccessError("Descriptor-relative no-follow directory access is unavailable")
    root = Path(expected_snapshot[0][0])
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise ResourceAccessError("Directory escaped the trusted root") from exc
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(root, flags)
    except OSError as exc:
        raise ResourceAccessError("Trusted root could not be pinned") from exc
    try:
        if _identity(os.fstat(descriptor)) != expected_snapshot[0][1]:
            raise ResourceAccessError("Trusted root identity changed")
        for index, component in enumerate(relative.parts, start=1):
            next_descriptor = os.open(component, flags, dir_fd=descriptor)
            info = os.fstat(next_descriptor)
            if (not stat.S_ISDIR(info.st_mode)
                    or _identity(info) != expected_snapshot[index][1]):
                os.close(next_descriptor)
                raise ResourceAccessError("Directory identity changed while opening path")
            os.close(descriptor)
            descriptor = next_descriptor
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _read_file(path: Path, snapshot: tuple) -> str:
    # Windows remains fail-closed until a native handle-pinned backend exists.
    if os.name == "nt" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ResourceAccessError("Safe handle-relative file reads are unavailable; read denied safely")
    parent_snapshot, target_identity = snapshot
    parent_fd = _open_pinned_directory(path.parent, parent_snapshot)
    descriptor = -1
    try:
        before = _assert_unchanged(path, "file", snapshot)
        if before.st_size > MAX_FILE_BYTES:
            raise ResourceAccessError("File exceeds the 1 MiB read limit")
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        try:
            descriptor = os.open(path.name, flags, dir_fd=parent_fd)
        except OSError as exc:
            raise ResourceAccessError("File could not be opened safely") from exc
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or _identity(opened) != target_identity:
            raise ResourceAccessError("File identity changed before reading")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = -1
            payload = stream.read(MAX_FILE_BYTES + 1)
        if len(payload) > MAX_FILE_BYTES:
            raise ResourceAccessError("File exceeds the 1 MiB read limit")
        current = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
        if (_is_reparse_or_link(current) or _identity(current) != _identity(opened)
                or _identity(os.fstat(parent_fd)) != parent_snapshot[-1][1]
                or _chain_snapshot(path.parent) != parent_snapshot):
            raise ResourceAccessError("File or parent identity changed while being read")
        return payload.decode("utf-8", errors="replace")
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        os.close(parent_fd)


def _list_folder(path: Path, snapshot: tuple) -> str:
    # Directory enumeration is intentionally unavailable on Windows until a
    # native handle-pinned implementation is reviewed and tested.
    if os.name == "nt":
        raise ResourceAccessError("Windows handle-pinned folder listing is unavailable; listing denied safely")
    parent_snapshot, target_identity = snapshot
    _assert_unchanged(path, "folder", snapshot)
    directory_fd = _open_pinned_directory(path, parent_snapshot)
    try:
        if _identity(os.fstat(directory_fd)) != target_identity:
            raise ResourceAccessError("Folder identity changed before listing")
        rows = []
        try:
            # scandir(fd) enumerates the already pinned directory, not a re-resolved path.
            with os.scandir(directory_fd) as entries:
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
        if (_identity(os.fstat(directory_fd)) != target_identity
                or _chain_snapshot(path) != parent_snapshot):
            raise ResourceAccessError("Folder identity changed while being listed")
        return "\\n".join(sorted(rows, key=str.casefold)) if rows else "Folder is empty."
    finally:
        os.close(directory_fd)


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
