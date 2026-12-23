"""Transactional, per-assistant VRM import and backup restore.

Unlike AvatarModelStore.save(), this service never deletes an existing backup.
Every replacement first retains the current model in a unique, profile-owned
backup directory and rolls back the directory switch if publication fails.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .avatar_model_store import AvatarModelStore, MAX_VRM_BYTES


class AvatarModelRestoreError(ValueError):
    """A VRM import or restore could not be completed safely."""


def _reject_symlink_components(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    for candidate in (absolute, *absolute.parents):
        if candidate.exists() or candidate.is_symlink():
            if candidate.is_symlink():
                raise AvatarModelRestoreError("Symlinked paths are not allowed")


def _regular_file(path: Path, *, max_bytes: int) -> bytes:
    _reject_symlink_components(path)
    try:
        info = path.lstat()
    except OSError as exc:
        raise AvatarModelRestoreError("Selected file is unavailable") from exc
    if not path.is_file() or path.is_symlink():
        raise AvatarModelRestoreError("Selected path is not a regular file")
    if info.st_size < 1 or info.st_size > max_bytes:
        raise AvatarModelRestoreError("Selected file size is outside the allowed range")
    data = path.read_bytes()
    if len(data) != info.st_size:
        raise AvatarModelRestoreError("Selected file changed while being read")
    return data


def _ensure_store_root(store: AvatarModelStore) -> Path:
    root = store.root
    _reject_symlink_components(root)
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink() or not root.is_dir():
        raise AvatarModelRestoreError("Avatar model storage root is unsafe")
    return root


def _backup_root(store: AvatarModelStore, profile_id: str, *, create: bool = True) -> Path | None:
    try:
        store.profile_dir(profile_id)  # validates profile identity and allowlist
    except ValueError as exc:
        raise AvatarModelRestoreError(str(exc)) from exc
    store_root = store.root
    _reject_symlink_components(store_root)
    if not store_root.exists() and not create:
        return None
    if create:
        store_root = _ensure_store_root(store)
    elif not store_root.is_dir():
        raise AvatarModelRestoreError("Avatar model storage root is unsafe")
    root = store_root / ".backups"
    _reject_symlink_components(root)
    if not root.exists() and not create:
        return None
    if create:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    profile_root = root / profile_id
    _reject_symlink_components(profile_root)
    if not profile_root.exists() and not create:
        return None
    if create:
        profile_root.mkdir(mode=0o700, exist_ok=True)
    if profile_root.is_symlink() or not profile_root.is_dir():
        raise AvatarModelRestoreError("Avatar backup directory is unsafe")
    return profile_root


def _read_model_directory(directory: Path, profile_id: str) -> tuple[bytes, dict]:
    if directory.is_symlink() or not directory.is_dir():
        raise AvatarModelRestoreError("Avatar model directory is not a regular directory")
    model = _regular_file(directory / "avatar.vrm", max_bytes=MAX_VRM_BYTES)
    metadata_bytes = _regular_file(directory / "metadata.json", max_bytes=16 * 1024)
    try:
        metadata = json.loads(metadata_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AvatarModelRestoreError("Avatar metadata is invalid") from exc
    if not isinstance(metadata, dict):
        raise AvatarModelRestoreError("Avatar metadata must be an object")
    if metadata.get("profile_id") != profile_id or metadata.get("file_name") != "avatar.vrm":
        raise AvatarModelRestoreError("Avatar metadata ownership mismatch")
    if metadata.get("size_bytes") != len(model):
        raise AvatarModelRestoreError("Avatar metadata size does not match the model")
    digest = hashlib.sha256(model).hexdigest()
    if metadata.get("sha256") != digest:
        raise AvatarModelRestoreError("Avatar model integrity check failed")
    try:
        details = AvatarModelStore.validate_vrm(model)
    except ValueError as exc:
        raise AvatarModelRestoreError(str(exc)) from exc
    for key, value in details.items():
        if metadata.get(key) != value:
            raise AvatarModelRestoreError("Avatar metadata does not match the validated VRM")
    return model, metadata


def _write_stage(store: AvatarModelStore, profile_id: str, data: bytes) -> Path:
    details = AvatarModelStore.validate_vrm(data)
    digest = hashlib.sha256(data).hexdigest()
    metadata = {
        "profile_id": profile_id,
        "file_name": "avatar.vrm",
        "size_bytes": len(data),
        "sha256": digest,
        "imported_at": datetime.now(timezone.utc).isoformat(),
        **details,
    }
    stage = Path(tempfile.mkdtemp(prefix=f".{profile_id}-restore-", dir=store.root))
    try:
        model_path = stage / "avatar.vrm"
        with model_path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        metadata_path = stage / "metadata.json"
        with metadata_path.open("x", encoding="utf-8") as stream:
            json.dump(metadata, stream, ensure_ascii=False, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        _read_model_directory(stage, profile_id)
        return stage
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def _retain_current(store: AvatarModelStore, profile_id: str) -> Path | None:
    current = store.profile_dir(profile_id)
    if not (current.exists() or current.is_symlink()):
        return None
    if current.is_symlink() or not current.is_dir():
        raise AvatarModelRestoreError("Existing avatar model directory is unsafe")
    _read_model_directory(current, profile_id)
    backup_parent = _backup_root(store, profile_id)
    backup = backup_parent / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:12])
    if backup.exists() or backup.is_symlink():
        raise AvatarModelRestoreError("A backup with this identifier already exists")
    os.replace(current, backup)
    return backup


def import_vrm_model(
    source_path: str | os.PathLike[str],
    profile_id: str,
    *,
    avatar_store: AvatarModelStore,
    replace_existing: bool = False,
) -> dict:
    """Import one validated VRM; replacement is opt-in and always backed up."""
    current = avatar_store.profile_dir(profile_id)
    source = Path(source_path)
    data = _regular_file(source, max_bytes=MAX_VRM_BYTES)
    try:
        AvatarModelStore.validate_vrm(data)
    except ValueError as exc:
        raise AvatarModelRestoreError(str(exc)) from exc
    managed_root = _ensure_store_root(avatar_store).resolve()
    try:
        source.resolve().relative_to(managed_root)
    except ValueError:
        pass
    else:
        raise AvatarModelRestoreError("Source model is already inside managed avatar storage")
    exists = current.exists() or current.is_symlink()
    if exists and not replace_existing:
        raise AvatarModelRestoreError("An avatar already exists; explicit replacement confirmation is required")
    stage = _write_stage(avatar_store, profile_id, data)
    backup = None
    try:
        backup = _retain_current(avatar_store, profile_id) if exists else None
        try:
            os.replace(stage, current)
        except Exception:
            if backup is not None and backup.exists() and not current.exists():
                os.replace(backup, current)
            raise
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
    return {
        "profile_id": profile_id,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
        "backup_id": backup.name if backup is not None else None,
        "replaced_existing": backup is not None,
    }


def list_avatar_model_backups(profile_id: str, *, avatar_store: AvatarModelStore) -> list[dict]:
    """List only integrity-checked backups belonging to the requested profile."""
    parent = _backup_root(avatar_store, profile_id, create=False)
    if parent is None:
        return []
    result = []
    for entry in sorted(parent.iterdir(), key=lambda item: item.name, reverse=True):
        if entry.is_symlink() or not entry.is_dir():
            raise AvatarModelRestoreError("Unexpected item in avatar backup storage")
        if not entry.name or entry.name.startswith(".") or "/" in entry.name or "\\" in entry.name:
            raise AvatarModelRestoreError("Invalid avatar backup identifier")
        data, metadata = _read_model_directory(entry, profile_id)
        result.append({
            "backup_id": entry.name,
            "profile_id": profile_id,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data),
            "imported_at": metadata.get("imported_at", ""),
        })
    return result


def archive_avatar_model(profile_id: str, *, avatar_store: AvatarModelStore) -> dict:
    """Remove one model from active use while preserving it as a restorable backup."""
    current = avatar_store.profile_dir(profile_id)
    if current.is_symlink() or not current.is_dir():
        raise AvatarModelRestoreError("No safe active avatar model is available to archive")
    data, metadata = _read_model_directory(current, profile_id)
    parent = _backup_root(avatar_store, profile_id, create=True)
    backup = parent / (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        + "-" + uuid.uuid4().hex[:12]
    )
    if backup.exists() or backup.is_symlink():
        raise AvatarModelRestoreError("A backup with this identifier already exists")
    os.replace(current, backup)
    try:
        avatar_store.set_hud_enabled(profile_id, False)
    except Exception:
        if backup.exists() and not current.exists():
            os.replace(backup, current)
        raise
    return {
        "profile_id": profile_id,
        "backup_id": backup.name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
        "imported_at": metadata.get("imported_at", ""),
    }


def restore_avatar_model_backup(
    profile_id: str,
    backup_id: str,
    *,
    avatar_store: AvatarModelStore,
) -> dict:
    """Restore one verified backup while retaining the current model as a new backup."""
    if not isinstance(backup_id, str) or not backup_id or backup_id in {".", ".."}:
        raise AvatarModelRestoreError("Invalid avatar backup identifier")
    if any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in backup_id):
        raise AvatarModelRestoreError("Invalid avatar backup identifier")
    parent = _backup_root(avatar_store, profile_id, create=False)
    if parent is None:
        raise AvatarModelRestoreError("No avatar backups are available for this assistant")
    current = avatar_store.profile_dir(profile_id)
    backup = parent / backup_id
    _reject_symlink_components(backup)
    if backup.parent != parent or backup.is_symlink() or not backup.is_dir():
        raise AvatarModelRestoreError("Selected backup does not belong to this assistant")
    data, metadata = _read_model_directory(backup, profile_id)
    stage = _write_stage(avatar_store, profile_id, data)
    retained = None
    try:
        retained = _retain_current(avatar_store, profile_id)
        try:
            os.replace(stage, current)
        except Exception:
            if retained is not None and retained.exists() and not current.exists():
                os.replace(retained, current)
            raise
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
    return {
        "profile_id": profile_id,
        "restored_backup_id": backup_id,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
        "current_model_backup_id": retained.name if retained is not None else None,
        "imported_at": metadata.get("imported_at", ""),
    }


__all__ = [
    "AvatarModelRestoreError",
    "import_vrm_model",
    "list_avatar_model_backups",
    "archive_avatar_model",
    "restore_avatar_model_backup",
]
