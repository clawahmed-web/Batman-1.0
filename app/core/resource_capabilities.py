"""Per-assistant operating-system resource capability policy.

This is deliberately separate from :mod:`core.permissions`, which governs
assistant-to-assistant data sharing. This module does not open files, launch
apps, browse URLs, or call platform APIs. Trusted UI code records an explicit
human decision here; resource adapters must call `authorize` immediately
before performing the operation.

Persistent grants are exact-resource and read-only. Mutations, link opening,
and phone-app launches are one-operation approvals only. No decision means
no access.
"""
from __future__ import annotations

import errno
import json
import math
import os
import re
import stat
import threading
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

STORE_VERSION = 1
ONE_TIME_TTL_SECONDS = 90.0
MAX_ONE_TIME_GRANTS = 128
DEFAULT_STORE_LOCK_TIMEOUT_SECONDS = 5.0
STORE_LOCK_POLL_INTERVAL_SECONDS = 0.05
MAX_STORE_LOCK_TIMEOUT_SECONDS = 300.0

# Independent manager objects in this process share an RLock. Persistent store
# transactions additionally take a platform OS lock in a stable sidecar file.
_STORE_LOCKS_GUARD = threading.Lock()
_STORE_LOCKS: dict[str, threading.RLock] = {}


def _store_lock_for(path: Path) -> threading.RLock:
    key = os.path.normcase(os.path.abspath(os.fspath(path)))
    with _STORE_LOCKS_GUARD:
        lock = _STORE_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _STORE_LOCKS[key] = lock
        return lock

_OPERATIONS = {
    "file": frozenset({"read", "write", "delete"}),
    "folder": frozenset({"list", "read", "write", "delete"}),
    "link": frozenset({"open"}),
    "phone_app": frozenset({"launch"}),
}
_PERSISTENT = frozenset({("file", "read"), ("folder", "list"), ("folder", "read")})
_APP_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def _resource_identity(resource_type: str, resource_id: str) -> str:
    if not isinstance(resource_id, str) or not resource_id.strip():
        raise ValueError("A specific resource identifier is required")
    value = resource_id.strip()
    if resource_type in {"file", "folder"}:
        # resolve(strict=False) normalizes aliases and existing symlink targets;
        # adapters must still re-check the final path at execution time to
        # prevent TOCTOU/symlink races.
        return str(Path(value).expanduser().resolve(strict=False))
    if resource_type == "link":
        parts = urlsplit(value)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            raise ValueError("Only explicit HTTP(S) links can be approved")
        if parts.username or parts.password:
            raise ValueError("Links containing embedded credentials are not supported")
        host = parts.hostname.encode("idna").decode("ascii").lower()
        port = parts.port
        netloc = host if port is None or (parts.scheme.lower(), port) in {
            ("http", 80), ("https", 443)
        } else f"{host}:{port}"
        # Fragments can select different client-side routes/content, so they
        # remain part of the exact approved link identity.
        return urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", parts.query, parts.fragment))
    if resource_type == "phone_app":
        if not _APP_ID.fullmatch(value):
            raise ValueError("Phone app identifier must be a package/app identifier")
        return value
    raise ValueError("Unsupported resource type")


class ResourceCapabilityManager:
    """Thread-safe, per-assistant, exact-resource capability grants."""

    def __init__(self, store_path: Path, audit_path: Path | None = None,
                 *, clock=time.monotonic,
                 lock_timeout_seconds: float = DEFAULT_STORE_LOCK_TIMEOUT_SECONDS):
        self._store_path = Path(store_path)
        self._audit_path = Path(audit_path) if audit_path else self._store_path.with_name(
            "resource_capability_audit.jsonl"
        )
        if isinstance(lock_timeout_seconds, bool) or not isinstance(lock_timeout_seconds, (int, float)):
            raise ValueError("Store lock timeout must be a finite non-negative number")
        try:
            timeout_value = float(lock_timeout_seconds)
        except (OverflowError, ValueError):
            raise ValueError("Store lock timeout must be a finite non-negative number")
        if not math.isfinite(timeout_value) or not 0 <= timeout_value <= MAX_STORE_LOCK_TIMEOUT_SECONDS:
            raise ValueError(
                f"Store lock timeout must be between 0 and {MAX_STORE_LOCK_TIMEOUT_SECONDS:g} seconds"
            )
        self._clock = clock
        self._lock_timeout_seconds = timeout_value
        self._lock = _store_lock_for(self._store_path)
        self._once: dict[tuple[str, str, str, str], float] = {}

    def _validate_store_parent(self) -> Path:
        """Require a real, private-enough parent directory before touching locks.

        POSIX ownership and write permissions are checked. Windows reparse
        points are rejected, but ACL ownership is not verified here.
        """
        parent = self._store_path.parent
        try:
            parent.mkdir(parents=True, exist_ok=True)
            info = parent.lstat()
        except OSError as exc:
            raise ValueError(
                "Resource capability store directory is unavailable; persistent access is disabled"
            ) from exc
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
                or (reparse_flag and getattr(info, "st_file_attributes", 0) & reparse_flag)):
            raise ValueError("Resource capability store directory must be a real non-link directory")
        if os.name != "nt":
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o022:
                raise ValueError(
                    "Resource capability store directory must be owned by this user and not group/world writable"
                )
        return parent

    @staticmethod
    def _validate_lock_metadata(info) -> None:
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)
                or (reparse_flag and getattr(info, "st_file_attributes", 0) & reparse_flag)):
            raise ValueError("Resource capability lock must be a regular non-link file")
        if os.name != "nt":
            if (info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) & 0o077
                    or getattr(info, "st_nlink", 1) != 1):
                raise ValueError(
                    "Resource capability lock must be user-owned, private, and have one link"
                )

    @staticmethod
    def _is_lock_contention(exc: OSError) -> bool:
        # POSIX flock and Windows byte-range locks use different error codes
        # for an ordinary busy lock. Other I/O errors must fail immediately.
        if os.name == "nt":
            # A locked byte range surfaces as EACCES from msvcrt.locking, and as
            # ERROR_LOCK_VIOLATION / ERROR_SHARING_VIOLATION from the Win32 call.
            contention_errnos = {
                errno.EACCES,
                errno.EAGAIN,
                getattr(errno, "EDEADLK", errno.EAGAIN),
            }
            return (exc.errno in contention_errnos
                    or getattr(exc, "winerror", None) in {33, 36})
        # On POSIX, flock reports a busy lock as EAGAIN/EWOULDBLOCK. EACCES there
        # means the file itself is not writable, which is not contention and must
        # fail closed instead of being retried.
        contention_errnos = {
            errno.EAGAIN,
            getattr(errno, "EWOULDBLOCK", errno.EAGAIN),
            getattr(errno, "EDEADLK", errno.EAGAIN),
        }
        return exc.errno in contention_errnos

    def _acquire_store_lock(self, stream) -> None:
        """Acquire the OS lock without waiting forever; fail closed on timeout."""
        deadline = time.monotonic() + self._lock_timeout_seconds
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError as exc:
                if not self._is_lock_contention(exc):
                    raise ValueError(
                        "Resource capability lock acquisition failed; persistent access is disabled"
                    ) from exc
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ValueError(
                        f"Resource capability lock timed out after {self._lock_timeout_seconds:g} seconds; "
                        "persistent access is disabled"
                    ) from exc
                time.sleep(min(STORE_LOCK_POLL_INTERVAL_SECONDS, remaining))

    @contextmanager
    def _store_transaction(self):
        """Serialize persistent store operations across threads and OS processes.

        The sidecar lock is stable across atomic JSON-store replacement. The
        parent directory must be trusted; path-based checks do not pin it
        against a hostile concurrent directory replacement.
        """
        with self._lock:
            parent = self._validate_store_parent()
            lock_path = self._store_path.with_name(self._store_path.name + ".lock")
            flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0)
            if os.name != "nt":
                flags |= getattr(os, "O_NOFOLLOW", 0)
            try:
                existing = lock_path.lstat()
            except FileNotFoundError:
                existing = None
            except OSError as exc:
                raise ValueError("Resource capability lock is unavailable; persistent access is disabled") from exc
            if existing is not None:
                self._validate_lock_metadata(existing)
            try:
                fd = os.open(lock_path, flags, 0o600)
            except OSError as exc:
                raise ValueError("Resource capability lock failed; persistent access is disabled") from exc

            try:
                opened = os.fstat(fd)
                self._validate_lock_metadata(opened)
                stream = os.fdopen(fd, "r+b")
                fd = None
            finally:
                if fd is not None:
                    os.close(fd)

            with stream:
                if os.name == "nt":
                    import msvcrt
                    if os.fstat(stream.fileno()).st_size == 0:
                        # Another process may be initialising the same lock file and
                        # already hold byte 0, so this write can fail with EACCES.
                        # Acquire the lock first, then initialise inside it.
                        try:
                            stream.seek(0)
                            stream.write(b"\x00")
                            stream.flush()
                        except OSError:
                            pass
                    stream.seek(0)
                    self._acquire_store_lock(stream)
                    try:
                        if os.fstat(stream.fileno()).st_size == 0:
                            stream.seek(0)
                            stream.write(b"\x00")
                            stream.flush()
                        yield
                    finally:
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    self._acquire_store_lock(stream)
                    try:
                        yield
                    finally:
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _profile(profile_id: str) -> str:
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise ValueError("A valid assistant profile is required")
        # Validate against the app's current profile registry, not a model-supplied name.
        from core.assistant_profiles import initialize_profiles
        profiles = initialize_profiles()
        if profile_id not in profiles:
            raise ValueError("Unknown assistant profile")
        return profile_id

    @staticmethod
    def _key(profile: str, resource_type: str, operation: str, identity: str) -> tuple[str, str, str, str]:
        return profile, resource_type, operation, identity

    def _audit(self, event: str, profile: str, resource_type: str, operation: str) -> None:
        row = {
            "at": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "profile": profile,
            "resource_type": resource_type,
            "operation": operation,
        }
        try:
            self._audit_path.parent.mkdir(parents=True, exist_ok=True)
            with self._audit_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            # An audit write failure never converts a denial into an approval.
            pass

    def _read_store(self) -> list[dict]:
        # Never follow a configured store symlink or accept a directory/device.
        # Open the validated file descriptor and read from that pinned handle,
        # rather than checking one pathname and reopening it later.
        try:
            entry = self._store_path.lstat()
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise ValueError("Resource capability store is unreadable; persistent access is disabled") from exc
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if (stat.S_ISLNK(entry.st_mode)
                or not stat.S_ISREG(entry.st_mode)
                or (reparse_flag and getattr(entry, "st_file_attributes", 0) & reparse_flag)):
            raise ValueError("Resource capability store must be a regular non-link file")
        fd = None
        try:
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(self._store_path, flags)
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode):
                raise ValueError("Resource capability store must be a regular non-link file")
            if (reparse_flag and getattr(opened, "st_file_attributes", 0) & reparse_flag):
                raise ValueError("Resource capability store must not be a reparse point")
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                fd = None
                data = json.load(stream)
        except (OSError, ValueError) as exc:
            raise ValueError("Resource capability store is unreadable; persistent access is disabled") from exc
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        if (not isinstance(data, dict) or type(data.get("version")) is not int
                or data.get("version") != STORE_VERSION or not isinstance(data.get("grants"), list)):
            raise ValueError("Resource capability store has an unsupported format")
        grants = []
        for index, row in enumerate(data["grants"]):
            if not isinstance(row, dict):
                raise ValueError(f"Resource capability store contains an invalid grant at row {index}; no changes were made")
            try:
                profile = self._profile(row.get("profile"))
                resource_type = row.get("resource_type")
                operation = row.get("operation")
                if resource_type not in _OPERATIONS or operation not in _OPERATIONS[resource_type]:
                    raise ValueError("Unsupported resource capability scope")
                if (resource_type, operation) not in _PERSISTENT:
                    raise ValueError("A persistent store contains a non-persistent operation")
                raw_identity = row.get("resource_id")
                identity = _resource_identity(resource_type, raw_identity)
                if identity != raw_identity:
                    raise ValueError("A persistent store contains a non-canonical resource identity")
            except (ValueError, TypeError, OSError, RuntimeError) as exc:
                raise ValueError(
                    f"Resource capability store contains an invalid or stale grant at row {index}; no changes were made"
                ) from exc
            grants.append({
                "profile": profile,
                "resource_type": resource_type,
                "operation": operation,
                "resource_id": identity,
                "created": str(row.get("created", "")),
            })
        return grants

    def _write_store(self, grants: list[dict]) -> None:
        """Durably stage a private store file, then atomically replace the live file."""
        parent = self._store_path.parent
        parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"version": STORE_VERSION, "grants": grants},
            indent=2,
            ensure_ascii=False,
        ) + "\n"
        fd = None
        temp_path = None
        try:
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{self._store_path.name}.",
                suffix=".tmp",
                dir=str(parent),
            )
            temp_path = Path(temp_name)
            if os.name != "nt":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                fd = None
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, self._store_path)
            temp_path = None
            # Flush the containing directory where supported so the rename
            # itself survives a sudden power loss. Some filesystems reject
            # directory fsync; the already-committed grant must still succeed.
            if os.name != "nt":
                try:
                    directory_fd = os.open(
                        str(parent), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                    )
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except OSError:
                    pass
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def approve_once(self, profile_id: str, resource_type: str,
                     operation: str, resource_id: str) -> None:
        """Record one UI-approved operation. The next authorize() consumes it."""
        profile = self._profile(profile_id)
        if resource_type not in _OPERATIONS or operation not in _OPERATIONS[resource_type]:
            raise ValueError("Unsupported resource operation")
        identity = _resource_identity(resource_type, resource_id)
        key = self._key(profile, resource_type, operation, identity)
        with self._lock:
            now = self._clock()
            self._once = {k: expiry for k, expiry in self._once.items() if expiry > now}
            if key not in self._once and len(self._once) >= MAX_ONE_TIME_GRANTS:
                raise RuntimeError("Too many pending one-time resource approvals")
            self._once[key] = now + ONE_TIME_TTL_SECONDS
        self._audit("approved_once", profile, resource_type, operation)

    def approve_always(self, profile_id: str, resource_type: str,
                       operation: str, resource_id: str) -> None:
        """Persist only exact-resource read/list grants; mutations are never persistent."""
        profile = self._profile(profile_id)
        if resource_type not in _OPERATIONS or operation not in _OPERATIONS[resource_type]:
            raise ValueError("Unsupported resource operation")
        if (resource_type, operation) not in _PERSISTENT:
            raise ValueError("This resource operation is one-time approval only")
        identity = _resource_identity(resource_type, resource_id)
        with self._store_transaction():
            grants = self._read_store()
            key = self._key(profile, resource_type, operation, identity)
            if not any(self._key(row["profile"], row["resource_type"], row["operation"],
                                 row["resource_id"]) == key for row in grants):
                grants.append({
                    "profile": profile,
                    "resource_type": resource_type,
                    "operation": operation,
                    "resource_id": identity,
                    "created": datetime.now(timezone.utc).isoformat(),
                })
                self._write_store(grants)
        self._audit("approved_always", profile, resource_type, operation)

    def authorize(self, profile_id: str, resource_type: str,
                  operation: str, resource_id: str) -> bool:
        """Default-deny check; one-time decisions are atomically consumed."""
        try:
            profile = self._profile(profile_id)
            if resource_type not in _OPERATIONS or operation not in _OPERATIONS[resource_type]:
                return False
            identity = _resource_identity(resource_type, resource_id)
        except (ValueError, TypeError):
            return False
        key = self._key(profile, resource_type, operation, identity)
        # One-time approvals are process-local by design. Consume them under
        # the in-process lock without waiting for the persistent cross-process
        # store lock; otherwise an unrelated process could stall a one-shot
        # UI-approved action even though no persistent state is consulted.
        with self._lock:
            now = self._clock()
            self._once = {k: expiry for k, expiry in self._once.items() if expiry > now}
            if key in self._once:
                self._once.pop(key, None)
                approved_once = True
            else:
                approved_once = False
        if approved_once:
            self._audit("authorized_once", profile, resource_type, operation)
            return True

        with self._store_transaction():
            try:
                allowed = any(
                    self._key(row["profile"], row["resource_type"], row["operation"],
                              row["resource_id"]) == key
                    for row in self._read_store()
                )
            except ValueError:
                allowed = False
        self._audit("authorized_persistent" if allowed else "denied", profile,
                    resource_type, operation)
        return allowed

    def revoke(self, profile_id: str, resource_type: str,
               operation: str, resource_id: str) -> bool:
        profile = self._profile(profile_id)
        if resource_type not in _OPERATIONS or operation not in _OPERATIONS[resource_type]:
            raise ValueError("Unsupported resource operation")
        identity = _resource_identity(resource_type, resource_id)
        key = self._key(profile, resource_type, operation, identity)
        with self._store_transaction():
            removed_once = self._once.pop(key, None) is not None
            grants = self._read_store()
            remaining = [
                row for row in grants
                if self._key(row["profile"], row["resource_type"], row["operation"],
                             row["resource_id"]) != key
            ]
            removed_persistent = len(remaining) != len(grants)
            if removed_persistent:
                self._write_store(remaining)
            removed = removed_once or removed_persistent
        self._audit("revoked" if removed else "revoke_missing", profile,
                    resource_type, operation)
        return removed

    def list_grants(self, profile_id: str | None = None) -> list[dict]:
        with self._store_transaction():
            grants = self._read_store()
            if profile_id is None:
                return [dict(row) for row in grants]
            profile = self._profile(profile_id)
            return [dict(row) for row in grants if row["profile"] == profile]
