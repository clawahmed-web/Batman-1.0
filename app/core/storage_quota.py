"""User-controlled local library quota and non-destructive storage inventory.

The quota is an application-level ceiling for data written through callers that
use reservations. It does not reserve filesystem blocks and cannot account for
writes made by unrelated programs. Inventory never follows symlinks and never
deletes or moves user data.
"""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


class StorageQuotaError(RuntimeError):
    """A requested write would exceed the configured library quota."""


class StorageScanError(OSError):
    """The library could not be measured safely and completely."""


@dataclass(frozen=True)
class StorageUsage:
    used_bytes: int
    quota_bytes: int
    reserved_bytes: int
    remaining_bytes: int
    usage_ratio: float
    warning: bool
    full: bool


@dataclass(frozen=True)
class StorageEntry:
    relative_path: str
    category: str
    size_bytes: int
    modified_at: float
    protected: bool
    symbolic_link: bool


@dataclass(frozen=True)
class StorageAudit:
    """One internally consistent measurement of a quota-managed root."""

    usage: StorageUsage
    category_bytes: tuple[tuple[str, int], ...]
    entries: tuple[StorageEntry, ...]

    @property
    def entry_count(self) -> int:
        return len(self.entries)


class StorageQuotaManager:
    """Measure a library and gate cooperating writes against a user quota.

    Protected paths are labels for review screens; this class deliberately has
    no delete operation. The caller must obtain explicit user confirmation for
    any destructive action.
    """

    def __init__(
        self,
        root: str | os.PathLike[str],
        quota_bytes: int,
        *,
        warning_ratio: float = 0.85,
        protected_paths=(),
    ) -> None:
        if root is None:
            raise ValueError("A library root is required")
        if type(quota_bytes) is not int or quota_bytes <= 0:
            raise ValueError("quota_bytes must be a positive integer")
        if (
            isinstance(warning_ratio, bool)
            or not isinstance(warning_ratio, (int, float))
            or not 0 < float(warning_ratio) <= 1
        ):
            raise ValueError("warning_ratio must be greater than 0 and at most 1")
        self._root = Path(root).expanduser().absolute()
        self._quota_bytes = quota_bytes
        self._warning_ratio = float(warning_ratio)
        self._protected = {
            self._normalise_relative(item) for item in protected_paths
        }
        self._reserved_bytes = 0
        self._lock = threading.RLock()

    @property
    def root(self) -> Path:
        return self._root

    @property
    def quota_bytes(self) -> int:
        with self._lock:
            return self._quota_bytes

    @staticmethod
    def _normalise_relative(value) -> str:
        if not isinstance(value, (str, os.PathLike)):
            raise ValueError("Protected paths must be relative paths")
        if not str(value).strip():
            raise ValueError("Protected paths cannot be empty")
        path = Path(value)
        if path.is_absolute() or ".." in path.parts or path == Path("."):
            raise ValueError("Protected paths must stay inside the library")
        return path.as_posix()

    def set_quota(self, quota_bytes: int) -> StorageUsage:
        """Change the ceiling without deleting or modifying existing files."""
        if type(quota_bytes) is not int or quota_bytes <= 0:
            raise ValueError("quota_bytes must be a positive integer")
        with self._lock:
            self._quota_bytes = quota_bytes
            return self.snapshot()

    def set_warning_ratio(self, warning_ratio: float) -> StorageUsage:
        if (
            isinstance(warning_ratio, bool)
            or not isinstance(warning_ratio, (int, float))
            or not 0 < float(warning_ratio) <= 1
        ):
            raise ValueError("warning_ratio must be greater than 0 and at most 1")
        with self._lock:
            self._warning_ratio = float(warning_ratio)
            return self.snapshot()

    def protect(self, relative_path: str, protected: bool = True) -> None:
        key = self._normalise_relative(relative_path)
        if type(protected) is not bool:
            raise ValueError("protected must be a boolean")
        with self._lock:
            if protected:
                self._protected.add(key)
            else:
                self._protected.discard(key)

    def _is_protected(self, relative_path: str) -> bool:
        return any(
            relative_path == protected
            or relative_path.startswith(protected.rstrip("/") + "/")
            for protected in self._protected
        )

    def _walk(self) -> list[StorageEntry]:
        absolute_root = Path(os.path.abspath(self._root))
        current = Path(absolute_root.anchor)
        for part in absolute_root.parts[1:]:
            current = current / part
            try:
                current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise StorageScanError("Could not inspect a library path component") from exc
            if current.is_symlink():
                raise StorageScanError("Library paths cannot traverse symbolic links")
        try:
            self._root.lstat()
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise StorageScanError("Could not inspect the library root") from exc
        if self._root.is_symlink():
            raise StorageScanError("Library root cannot be a symbolic link")
        entries: list[StorageEntry] = []

        def fail_scan(error):
            raise StorageScanError("Could not scan the complete library") from error

        try:
            for current, dirs, files in os.walk(
                self._root, topdown=True, followlinks=False, onerror=fail_scan
            ):
                current_path = Path(current)
                safe_dirs = []
                for name in dirs:
                    candidate = current_path / name
                    try:
                        if candidate.is_symlink():
                            info = candidate.lstat()
                            relative = candidate.relative_to(self._root).as_posix()
                            entries.append(
                                StorageEntry(
                                    relative_path=relative,
                                    category=relative.split("/", 1)[0],
                                    size_bytes=max(0, info.st_size),
                                    modified_at=info.st_mtime,
                                    protected=self._is_protected(relative),
                                    symbolic_link=True,
                                )
                            )
                        else:
                            safe_dirs.append(name)
                    except OSError as exc:
                        raise StorageScanError("Could not inspect a library directory") from exc
                dirs[:] = safe_dirs
                for name in files:
                    candidate = current_path / name
                    try:
                        info = candidate.lstat()
                    except OSError as exc:
                        raise StorageScanError("Could not inspect a library item") from exc
                    relative = candidate.relative_to(self._root).as_posix()
                    category = relative.split("/", 1)[0]
                    entries.append(
                        StorageEntry(
                            relative_path=relative,
                            category=category,
                            size_bytes=max(0, info.st_size),
                            modified_at=info.st_mtime,
                            protected=self._is_protected(relative),
                            symbolic_link=candidate.is_symlink(),
                        )
                    )
        except StorageScanError:
            raise
        except OSError as exc:
            raise StorageScanError("Could not scan the complete library") from exc
        return entries

    def audit(self) -> StorageAudit:
        """Measure usage, category totals and entries from exactly one safe scan."""
        with self._lock:
            entries = tuple(sorted(
                self._walk(),
                key=lambda item: (-item.size_bytes, item.relative_path),
            ))
            used = sum(item.size_bytes for item in entries)
            remaining = max(0, self._quota_bytes - used - self._reserved_bytes)
            ratio = (used + self._reserved_bytes) / self._quota_bytes
            totals: dict[str, int] = {}
            for item in entries:
                totals[item.category] = totals.get(item.category, 0) + item.size_bytes
            categories = tuple(sorted(
                totals.items(), key=lambda pair: (-pair[1], pair[0])
            ))
            usage = StorageUsage(
                used_bytes=used,
                quota_bytes=self._quota_bytes,
                reserved_bytes=self._reserved_bytes,
                remaining_bytes=remaining,
                usage_ratio=ratio,
                warning=ratio >= self._warning_ratio,
                full=used + self._reserved_bytes >= self._quota_bytes,
            )
            return StorageAudit(
                usage=usage,
                category_bytes=categories,
                entries=entries,
            )

    def inventory(self) -> tuple[StorageEntry, ...]:
        """Return a complete, largest-first file inventory without mutating it."""
        return self.audit().entries

    def usage_by_category(self) -> dict[str, int]:
        """Return measured bytes grouped by top-level library category."""
        return dict(self.audit().category_bytes)

    def snapshot(self) -> StorageUsage:
        return self.audit().usage

    @contextmanager
    def reserve(self, additional_bytes: int) -> Iterator[None]:
        """Atomically admit a cooperating write, then release its reservation.

        Callers must hold this context for the entire write operation. If the
        write fails, the reservation is still released and no cleanup occurs.
        """
        if type(additional_bytes) is not int or additional_bytes < 0:
            raise ValueError("additional_bytes must be a non-negative integer")
        with self._lock:
            used = sum(item.size_bytes for item in self._walk())
            available = self._quota_bytes - used - self._reserved_bytes
            if additional_bytes > available:
                raise StorageQuotaError(
                    f"Library quota exceeded: need {additional_bytes} bytes, "
                    f"only {max(0, available)} bytes remain"
                )
            self._reserved_bytes += additional_bytes
        try:
            yield
        finally:
            with self._lock:
                self._reserved_bytes = max(0, self._reserved_bytes - additional_bytes)
