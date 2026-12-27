"""Independent, user-configurable storage quotas for each assistant memory.

Settings live outside memory roots. Reads are non-mutating; writes are atomic.
The quota gates cooperating memory writes only and never prunes or deletes data.
"""
from __future__ import annotations

import json
import os
import re
import stat
import tempfile
from contextlib import nullcontext
from pathlib import Path
from threading import RLock

from core.storage_quota import StorageQuotaError, StorageQuotaManager

DEFAULT_QUOTA_BYTES = 10 * 1024 * 1024
DEFAULT_WARNING_RATIO = 0.85
_SCHEMA_VERSION = 1
_PROFILE_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
_lock = RLock()


class AssistantMemoryQuotaError(RuntimeError):
    """A quota preference could not be read or safely applied."""


def _settings_path() -> Path:
    from core.paths import config_dir
    return config_dir() / "assistant_memory_quotas.json"


def _validate_profile_id(profile_id: str) -> str:
    if not isinstance(profile_id, str) or not _PROFILE_ID.fullmatch(profile_id):
        raise ValueError("Invalid assistant profile ID")
    return profile_id


def _reject_symlink_components(path: Path, *, include_leaf: bool = True) -> None:
    """Reject symlink traversal in settings paths, including existing parents."""
    absolute = Path(os.path.abspath(path))
    checked = absolute.parts if include_leaf else absolute.parts[:-1]
    current = Path(absolute.anchor)
    for part in checked[1:]:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise AssistantMemoryQuotaError("Assistant memory quota path cannot be inspected safely") from exc
        if stat.S_ISLNK(info.st_mode):
            raise AssistantMemoryQuotaError("Assistant memory quota paths cannot traverse symbolic links")


def _read_settings(path: Path) -> dict:
    _reject_symlink_components(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return {"schema_version": _SCHEMA_VERSION, "default_quota_bytes": DEFAULT_QUOTA_BYTES,
                "warning_ratio": DEFAULT_WARNING_RATIO, "profiles": {}}
    except OSError as exc:
        raise AssistantMemoryQuotaError("Assistant memory quota settings cannot be inspected") from exc
    if path.is_symlink() or info.st_size > 64 * 1024:
        raise AssistantMemoryQuotaError("Assistant memory quota settings are unsafe or too large")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise AssistantMemoryQuotaError("Assistant memory quota settings are unreadable; no memory was changed") from exc
    if not isinstance(value, dict) or set(value) != {
        "schema_version", "default_quota_bytes", "warning_ratio", "profiles"
    }:
        raise AssistantMemoryQuotaError("Assistant memory quota settings have an invalid structure")
    if type(value["schema_version"]) is not int or value["schema_version"] != _SCHEMA_VERSION:
        raise AssistantMemoryQuotaError("Unsupported assistant memory quota settings version")
    if type(value["default_quota_bytes"]) is not int or value["default_quota_bytes"] <= 0:
        raise AssistantMemoryQuotaError("Invalid default assistant memory quota")
    ratio = value["warning_ratio"]
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not 0 < ratio <= 1:
        raise AssistantMemoryQuotaError("Invalid assistant memory warning threshold")
    profiles = value["profiles"]
    if not isinstance(profiles, dict):
        raise AssistantMemoryQuotaError("Invalid per-assistant memory quota map")
    for key, quota in profiles.items():
        if not _PROFILE_ID.fullmatch(key) or type(quota) is not int or quota <= 0:
            raise AssistantMemoryQuotaError("Invalid per-assistant memory quota entry")
    return value


def _write_settings(path: Path, value: dict) -> None:
    try:
        _reject_symlink_components(path, include_leaf=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        _reject_symlink_components(path, include_leaf=False)
        if path.is_symlink():
            raise AssistantMemoryQuotaError("Quota settings path cannot be a symbolic link")
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        with tempfile.NamedTemporaryFile(mode="wb", prefix=".assistant-memory-quota-", suffix=".tmp",
                                         dir=path.parent, delete=False) as handle:
            temp_name = handle.name
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.chmod(temp_name, 0o600)
        except OSError:
            pass
        os.replace(temp_name, path)
    except AssistantMemoryQuotaError:
        raise
    except OSError as exc:
        raise AssistantMemoryQuotaError("Assistant memory quota settings could not be saved") from exc
    finally:
        if "temp_name" in locals() and os.path.exists(temp_name):
            try:
                os.unlink(temp_name)
            except OSError:
                pass


def _quota_for(profile_id: str, settings_path: Path | None = None) -> tuple[int, float]:
    _validate_profile_id(profile_id)
    path = Path(settings_path) if settings_path is not None else _settings_path()
    with _lock:
        settings = _read_settings(path)
    return settings["profiles"].get(profile_id, settings["default_quota_bytes"]), float(settings["warning_ratio"])


def set_assistant_memory_quota(
    profile_id: str, quota_bytes: int, *, settings_path: str | os.PathLike[str] | None = None
) -> dict:
    """Set one profile's ceiling; existing memory is never altered or trimmed."""
    _validate_profile_id(profile_id)
    if type(quota_bytes) is not int or quota_bytes <= 0:
        raise ValueError("quota_bytes must be a positive integer")
    path = Path(settings_path) if settings_path is not None else _settings_path()
    with _lock:
        settings = _read_settings(path)
        settings["profiles"][profile_id] = quota_bytes
        _write_settings(path, settings)
    return {"profile_id": profile_id, "quota_bytes": quota_bytes}


def assistant_memory_quota_snapshot(
    profile_id: str, memory_path: str | os.PathLike[str] | None = None,
    *, settings_path: str | os.PathLike[str] | None = None,
) -> dict:
    """Return exact usage for one assistant without creating or changing files."""
    _validate_profile_id(profile_id)
    if memory_path is None:
        from memory.memory_manager import memory_path_for_profile_readonly
        memory_path = memory_path_for_profile_readonly(profile_id)
    path = Path(memory_path).expanduser().absolute()
    quota, warning_ratio = _quota_for(profile_id, Path(settings_path) if settings_path is not None else None)
    # A legacy JARVIS store can still be exposed at memory/long_term.json
    # until the first write migrates it. Never scan the shared memory parent:
    # that would charge other assistants and unrelated task data to JARVIS.
    if path.name == "long_term.json" and path.parent.name != profile_id:
        absolute = Path(os.path.abspath(path))
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise AssistantMemoryQuotaError("Legacy assistant memory cannot be inspected safely") from exc
            if stat.S_ISLNK(info.st_mode):
                raise AssistantMemoryQuotaError("Legacy assistant memory cannot traverse symbolic links")
        try:
            info = path.lstat()
        except FileNotFoundError:
            used = 0
        except OSError as exc:
            raise AssistantMemoryQuotaError("Legacy assistant memory cannot be measured safely") from exc
        else:
            if not stat.S_ISREG(info.st_mode):
                raise AssistantMemoryQuotaError("Legacy assistant memory must be a regular file")
            used = max(0, info.st_size)
        ratio = used / quota
        return {
            "profile_id": profile_id, "used_bytes": used, "quota_bytes": quota,
            "remaining_bytes": max(0, quota - used), "usage_ratio": ratio,
            "warning": ratio >= warning_ratio, "full": used >= quota,
        }

    manager = StorageQuotaManager(path.parent, quota, warning_ratio=warning_ratio)
    usage = manager.snapshot()
    return {
        "profile_id": profile_id,
        "used_bytes": usage.used_bytes,
        "quota_bytes": usage.quota_bytes,
        "remaining_bytes": usage.remaining_bytes,
        "usage_ratio": usage.usage_ratio,
        "warning": usage.warning,
        "full": usage.full,
    }


def reserve_assistant_memory_write(
    profile_id: str, memory_path: str | os.PathLike[str], new_size_bytes: int,
    *, settings_path: str | os.PathLike[str] | None = None,
):
    """Return a reservation context for the net growth of a profile memory file."""
    _validate_profile_id(profile_id)
    if type(new_size_bytes) is not int or new_size_bytes < 0:
        raise ValueError("new_size_bytes must be a non-negative integer")
    path = Path(memory_path).expanduser().absolute()
    try:
        info = path.lstat()
    except FileNotFoundError:
        current_size = 0
    except OSError as exc:
        raise AssistantMemoryQuotaError("Existing assistant memory cannot be measured safely") from exc
    else:
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            raise AssistantMemoryQuotaError("Assistant memory path must be a regular, non-symlink file")
        current_size = max(0, info.st_size)
    quota, warning_ratio = _quota_for(profile_id, Path(settings_path) if settings_path is not None else None)
    if new_size_bytes < current_size:
        # Explicit manual deletion/reduction must remain possible when a user
        # lowers the quota below current usage.
        return nullcontext()

    # Before migration, JARVIS may still write to memory/long_term.json.
    # Its quota belongs to that one file, not the shared memory directory:
    # scanning the parent would charge ALFRED and other profiles to JARVIS.
    if path.name == "long_term.json" and path.parent.name != profile_id:
        absolute = Path(os.path.abspath(path))
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise AssistantMemoryQuotaError("Legacy assistant memory cannot be inspected safely") from exc
            if stat.S_ISLNK(info.st_mode):
                raise AssistantMemoryQuotaError("Legacy assistant memory cannot traverse symbolic links")
        if current_size + (new_size_bytes - current_size) > quota:
            raise StorageQuotaError("Legacy assistant memory write exceeds its profile quota")
        return nullcontext()

    manager = StorageQuotaManager(path.parent, quota, warning_ratio=warning_ratio)
    return manager.reserve(max(0, new_size_bytes - current_size))


__all__ = [
    "DEFAULT_QUOTA_BYTES", "DEFAULT_WARNING_RATIO", "AssistantMemoryQuotaError",
    "StorageQuotaError", "assistant_memory_quota_snapshot",
    "reserve_assistant_memory_write", "set_assistant_memory_quota",
]
