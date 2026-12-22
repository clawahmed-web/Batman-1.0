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

    def protect(self, relative_path: str, protected: bool = True) -> None:
        key = self._normalise_relative(relative_path)
        if type(protected) is not bool:
            raise ValueError("protected must be a boolean")
        with self._lock:
            if protected:
                self._protected.add(key)
            else:
                self._protected.discard(key)

    def _walk(self) -> list[StorageEntry]:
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
                                    protected=relative in self._protected,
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
                            protected=relative in self._protected,
                            symbolic_link=candidate.is_symlink(),
                        )
                    )
        except StorageScanError:
            raise
        except OSError as exc:
            raise StorageScanError("Could not scan the complete library") from exc
        return entries

    def inventory(self) -> tuple[StorageEntry, ...]:
        """Return a complete, largest-first file inventory without mutating it."""
        with self._lock:
            return tuple(sorted(self._walk(), key=lambda item: (-item.size_bytes, item.relative_path)))

    def usage_by_category(self) -> dict[str, int]:
        """Return measured bytes grouped by top-level library category."""
        with self._lock:
            totals: dict[str, int] = {}
            for item in self._walk():
                totals[item.category] = totals.get(item.category, 0) + item.size_bytes
            return dict(sorted(totals.items(), key=lambda pair: (-pair[1], pair[0])))

    def snapshot(self) -> StorageUsage:
        with self._lock:
            entries = self._walk()
            used = sum(item.size_bytes for item in entries)
            remaining = max(0, self._quota_bytes - used - self._reserved_bytes)
            ratio = (used + self._reserved_bytes) / self._quota_bytes
            return StorageUsage(
                used_bytes=used,
                quota_bytes=self._quota_bytes,
                reserved_bytes=self._reserved_bytes,
                remaining_bytes=remaining,
                usage_ratio=ratio,
                warning=ratio >= self._warning_ratio,
                full=used + self._reserved_bytes >= self._quota_bytes,
            )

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


@dataclass(frozen=True)
class StoragePreferences:
    """Persistable user choices for live, archive and recovery locations."""

    library_path: str
    library_quota_bytes: int
    archive_path: str | None = None
    archive_quota_bytes: int | None = None
    backup_path: str | None = None
    warning_ratio: float = 0.85

    def __post_init__(self):
        import ntpath

        for field_name in ("library_path", "archive_path", "backup_path"):
            value = getattr(self, field_name)
            if value is None and field_name != "library_path":
                continue
            if not isinstance(value, str) or not value.strip() or "\\x00" in value:
                raise ValueError(field_name + " must be a non-empty path")
            if not (os.path.isabs(value) or ntpath.isabs(value)):
                raise ValueError(field_name + " must be an absolute path")
        if type(self.library_quota_bytes) is not int or self.library_quota_bytes <= 0:
            raise ValueError("library_quota_bytes must be a positive integer")
        if self.archive_quota_bytes is not None and (
            type(self.archive_quota_bytes) is not int or self.archive_quota_bytes <= 0
        ):
            raise ValueError("archive_quota_bytes must be a positive integer")
        if (
            isinstance(self.warning_ratio, bool)
            or not isinstance(self.warning_ratio, (int, float))
            or not 0 < float(self.warning_ratio) <= 1
        ):
            raise ValueError("warning_ratio must be greater than 0 and at most 1")
        if self.archive_path and self.archive_path.casefold() == self.library_path.casefold():
            raise ValueError("Archive and live library paths must be different")

    def to_dict(self) -> dict:
        return {
            "library_path": self.library_path,
            "library_quota_bytes": self.library_quota_bytes,
            "archive_path": self.archive_path,
            "archive_quota_bytes": self.archive_quota_bytes,
            "backup_path": self.backup_path,
            "warning_ratio": float(self.warning_ratio),
        }

    @classmethod
    def from_dict(cls, raw: object) -> "StoragePreferences":
        expected = {
            "library_path", "library_quota_bytes", "archive_path",
            "archive_quota_bytes", "backup_path", "warning_ratio",
        }
        if not isinstance(raw, dict) or set(raw) != expected:
            raise ValueError("Invalid storage preferences schema")
        return cls(**raw)


class StoragePreferencesStore:
    """Atomic local settings file kept outside the user-data library."""

    _SCHEMA_VERSION = 1
    _MAX_CONFIG_BYTES = 64 * 1024

    def __init__(self, path: str | os.PathLike[str]) -> None:
        if path is None:
            raise ValueError("A storage preferences file path is required")
        self._path = Path(path).expanduser()
        self._lock = threading.RLock()

    def load(self) -> StoragePreferences | None:
        with self._lock:
            try:
                info = self._path.lstat()
            except FileNotFoundError:
                return None
            if self._path.is_symlink() or info.st_size > self._MAX_CONFIG_BYTES:
                raise ValueError("Storage preferences file is unsafe or too large")
            try:
                raw = __import__("json").loads(self._path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ValueError) as exc:
                raise ValueError("Storage preferences could not be read") from exc
            if (
                not isinstance(raw, dict)
                or type(raw.get("schema_version")) is not int
                or raw.get("schema_version") != self._SCHEMA_VERSION
            ):
                raise ValueError("Unsupported storage preferences version")
            return StoragePreferences.from_dict(raw.get("preferences"))

    def save(self, preferences: StoragePreferences) -> Path:
        import json
        import tempfile

        if not isinstance(preferences, StoragePreferences):
            raise ValueError("preferences must be StoragePreferences")
        payload = json.dumps(
            {
                "schema_version": self._SCHEMA_VERSION,
                "preferences": preferences.to_dict(),
            },
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        with self._lock:
            try:
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    prefix=".storage-preferences-",
                    suffix=".tmp",
                    dir=self._path.parent,
                    delete=False,
                ) as handle:
                    temporary = handle.name
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                try:
                    os.chmod(temporary, 0o600)
                except OSError:
                    pass
                os.replace(temporary, self._path)
                temporary = None
            finally:
                if temporary is not None:
                    try:
                        os.unlink(temporary)
                    except OSError:
                        pass
        return self._path
