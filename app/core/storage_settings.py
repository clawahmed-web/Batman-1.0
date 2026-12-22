"""Persistent user-selected locations and independent storage quotas.

The settings file is intentionally stored at an application-config path chosen
by the caller, not inside the conversation library being measured.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


_SCHEMA_VERSION = 1
_LOCATION_FIELDS = ("conversation_root", "archive_root", "backup_root")


def directory_has_entries(directory: str | os.PathLike[str]) -> bool:
    """Return whether a configured folder contains anything; fail closed on unsafe paths."""
    path = Path(directory).expanduser()
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ValueError("Existing storage path cannot be inspected") from exc
        if current.is_symlink():
            raise ValueError("Existing storage path cannot traverse symbolic links")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise ValueError("Existing storage directory cannot be inspected") from exc
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Existing storage path must be a real directory")
    try:
        with os.scandir(path) as entries:
            return next(entries, None) is not None
    except OSError as exc:
        raise ValueError("Existing storage directory cannot be read") from exc


@dataclass(frozen=True)
class LibraryStorageSettings:
    conversation_root: str
    conversation_quota_bytes: int
    archive_root: str | None = None
    archive_quota_bytes: int | None = None
    backup_root: str | None = None
    backup_quota_bytes: int | None = None
    warning_ratio: float = 0.85

    def __post_init__(self) -> None:
        for field in _LOCATION_FIELDS:
            value = getattr(self, field)
            if value is None and field != "conversation_root":
                continue
            if not isinstance(value, str) or not value.strip():
                raise ValueError(field + " must be a non-empty path")
            path = Path(value).expanduser()
            if not path.is_absolute():
                raise ValueError(field + " must be an absolute path")
            if ".." in path.parts:
                raise ValueError(field + " cannot contain parent traversal")
        for field in (
            "conversation_quota_bytes",
            "archive_quota_bytes",
            "backup_quota_bytes",
        ):
            value = getattr(self, field)
            if value is None and field != "conversation_quota_bytes":
                continue
            if type(value) is not int or value <= 0:
                raise ValueError(field + " must be a positive integer")
        if (
            isinstance(self.warning_ratio, bool)
            or not isinstance(self.warning_ratio, (int, float))
            or not 0 < float(self.warning_ratio) <= 1
        ):
            raise ValueError("warning_ratio must be greater than 0 and at most 1")

        configured = []
        for field in _LOCATION_FIELDS:
            value = getattr(self, field)
            if value is not None:
                configured.append((field, Path(value).expanduser().resolve(strict=False)))
        for index, (left_name, left) in enumerate(configured):
            for right_name, right in configured[index + 1:]:
                if left == right or left in right.parents or right in left.parents:
                    raise ValueError(
                        left_name + " and " + right_name
                        + " must be separate, non-overlapping directories"
                    )

    def to_dict(self) -> dict:
        return {
            "schema_version": _SCHEMA_VERSION,
            "conversation_root": self.conversation_root,
            "conversation_quota_bytes": self.conversation_quota_bytes,
            "archive_root": self.archive_root,
            "archive_quota_bytes": self.archive_quota_bytes,
            "backup_root": self.backup_root,
            "backup_quota_bytes": self.backup_quota_bytes,
            "warning_ratio": float(self.warning_ratio),
        }

    @classmethod
    def from_dict(cls, value: object) -> "LibraryStorageSettings":
        if not isinstance(value, dict) or type(value.get("schema_version")) is not int:
            raise ValueError("Invalid storage settings document")
        if value["schema_version"] != _SCHEMA_VERSION:
            raise ValueError("Unsupported storage settings version")
        expected = {
            "schema_version",
            "conversation_root",
            "conversation_quota_bytes",
            "archive_root",
            "archive_quota_bytes",
            "backup_root",
            "backup_quota_bytes",
            "warning_ratio",
        }
        if set(value) != expected:
            raise ValueError("Unexpected or missing storage settings fields")
        return cls(
            conversation_root=value["conversation_root"],
            conversation_quota_bytes=value["conversation_quota_bytes"],
            archive_root=value["archive_root"],
            archive_quota_bytes=value["archive_quota_bytes"],
            backup_root=value["backup_root"],
            backup_quota_bytes=value["backup_quota_bytes"],
            warning_ratio=value["warning_ratio"],
        )


class LibraryStorageSettingsStore:
    """Atomic persistence for storage paths and quota preferences."""

    def __init__(self, settings_file: str | os.PathLike[str]) -> None:
        if settings_file is None:
            raise ValueError("A settings file path is required")
        self._path = Path(settings_file).expanduser().absolute()

    @property
    def path(self) -> Path:
        return self._path

    def _validate_external_location(self, settings: LibraryStorageSettings) -> None:
        config_path = self._path.resolve(strict=False)
        for field in _LOCATION_FIELDS:
            value = getattr(settings, field)
            if value is None:
                continue
            root = Path(value).expanduser().resolve(strict=False)
            if config_path == root or root in config_path.parents:
                raise ValueError("Storage settings must be kept outside managed data roots")

    def save(self, settings: LibraryStorageSettings) -> Path:
        if not isinstance(settings, LibraryStorageSettings):
            raise ValueError("settings must be LibraryStorageSettings")
        self._validate_external_location(settings)
        try:
            if self._path.is_symlink():
                raise ValueError("Storage settings path cannot be a symbolic link")
        except OSError as exc:
            raise ValueError("Storage settings path cannot be inspected") from exc
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            settings.to_dict(), ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".storage-settings-", suffix=".tmp",
                dir=self._path.parent, delete=False,
            ) as handle:
                temp_name = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(temp_name, 0o600)
            except OSError:
                pass
            os.replace(temp_name, self._path)
            temp_name = None
            if os.name != "nt":
                directory_fd = None
                try:
                    directory_fd = os.open(self._path.parent, os.O_RDONLY)
                    os.fsync(directory_fd)
                except OSError:
                    pass
                finally:
                    if directory_fd is not None:
                        os.close(directory_fd)
        finally:
            if temp_name is not None:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
        return self._path

    def load(self) -> LibraryStorageSettings | None:
        try:
            info = self._path.lstat()
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise ValueError("Storage settings file cannot be inspected") from exc
        if self._path.is_symlink() or info.st_size > 64 * 1024:
            raise ValueError("Storage settings file is unsafe or too large")
        try:
            raw = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError("Storage settings file cannot be read") from exc
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, RecursionError) as exc:
            raise ValueError("Storage settings file is corrupt") from exc
        settings = LibraryStorageSettings.from_dict(value)
        self._validate_external_location(settings)
        return settings
