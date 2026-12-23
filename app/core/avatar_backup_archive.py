"""P208.60 profile-independent inventory and export for retained VRM backups."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .avatar_model_restore import (
    AvatarModelRestoreError,
    _read_model_directory,
    _reject_symlink_components,
    restore_avatar_model_backup,
)
from .avatar_model_store import PROFILE_ID


_ARCHIVE_ROOT_NAME = ".backups"
_MAX_MANIFEST_BYTES = 16 * 1024


def _archive_root(avatar_store) -> Path | None:
    root = Path(avatar_store.root)
    _reject_symlink_components(root)
    if not root.exists():
        return None
    if root.is_symlink() or not root.is_dir():
        raise AvatarModelRestoreError("Avatar model storage root is unsafe")
    backup_root = root / _ARCHIVE_ROOT_NAME
    _reject_symlink_components(backup_root)
    if not backup_root.exists():
        return None
    if backup_root.is_symlink() or not backup_root.is_dir():
        raise AvatarModelRestoreError("Avatar backup archive root is unsafe")
    return backup_root


def _validate_backup_id(backup_id: str) -> None:
    if (
        not isinstance(backup_id, str)
        or not backup_id
        or backup_id in {".", ".."}
        or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in backup_id)
    ):
        raise AvatarModelRestoreError("Invalid avatar backup identifier")


def _owned_backup(backup_root: Path, profile_id: str, backup_id: str) -> Path:
    if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
        raise AvatarModelRestoreError("Invalid original assistant profile identity")
    _validate_backup_id(backup_id)
    profile_root = backup_root / profile_id
    _reject_symlink_components(profile_root)
    if profile_root.is_symlink() or not profile_root.is_dir():
        raise AvatarModelRestoreError("Original assistant backup archive is unavailable")
    backup = profile_root / backup_id
    _reject_symlink_components(backup)
    if backup.parent != profile_root or backup.is_symlink() or not backup.is_dir():
        raise AvatarModelRestoreError("Selected backup does not belong to the original assistant")
    return backup


def list_retained_avatar_backups(
    *,
    avatar_store,
    active_profile_ids: Iterable[str],
) -> list[dict]:
    """List integrity-checked backups, including those whose assistant was removed.

    The caller supplies the current profile registry explicitly. Ownership always
    remains the original profile_id; this function never reassigns a backup.
    """
    if isinstance(active_profile_ids, (str, bytes)):
        raise ValueError("Active assistant identities must be an iterable of profile IDs")
    active = set(active_profile_ids)
    if any(not isinstance(item, str) or not PROFILE_ID.fullmatch(item) for item in active):
        raise ValueError("Active assistant registry contains an invalid profile identity")
    backup_root = _archive_root(avatar_store)
    if backup_root is None:
        return []

    result = []
    for profile_root in sorted(backup_root.iterdir(), key=lambda item: item.name):
        if profile_root.is_symlink() or not profile_root.is_dir():
            raise AvatarModelRestoreError("Unexpected item in avatar backup archive root")
        profile_id = profile_root.name
        if not PROFILE_ID.fullmatch(profile_id):
            raise AvatarModelRestoreError("Invalid original assistant identity in backup archive")
        for backup in sorted(profile_root.iterdir(), key=lambda item: item.name, reverse=True):
            if backup.is_symlink() or not backup.is_dir():
                raise AvatarModelRestoreError("Unexpected item in assistant backup archive")
            _validate_backup_id(backup.name)
            data, metadata = _read_model_directory(backup, profile_id)
            result.append({
                "profile_id": profile_id,
                "profile_active": profile_id in active,
                "backup_id": backup.name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "size_bytes": len(data),
                "imported_at": metadata.get("imported_at", ""),
            })
    return result


def export_retained_avatar_backup(
    profile_id: str,
    backup_id: str,
    destination_path: str | os.PathLike[str],
    *,
    avatar_store,
) -> dict:
    """Export one verified backup as a single ownership-preserving ZIP package.

    The package contains only fixed relative member names; it cannot contain
    caller-controlled paths. Destination creation is no-clobber: an existing
    file or symlink is never overwritten.
    """
    backup_root = _archive_root(avatar_store)
    if backup_root is None:
        raise AvatarModelRestoreError("No retained avatar backup archive is available")
    backup = _owned_backup(backup_root, profile_id, backup_id)
    model, metadata = _read_model_directory(backup, profile_id)
    metadata_bytes = json.dumps(
        metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    if len(metadata_bytes) > _MAX_MANIFEST_BYTES:
        raise AvatarModelRestoreError("Avatar backup metadata exceeds the export limit")

    destination = Path(destination_path).expanduser().absolute()
    _reject_symlink_components(destination.parent)
    if not destination.parent.exists() or not destination.parent.is_dir():
        raise AvatarModelRestoreError("Export destination directory is unavailable")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Export destination already exists; refusing to overwrite")

    manifest = {
        "schema_version": 1,
        "original_profile_id": profile_id,
        "backup_id": backup_id,
        "sha256": hashlib.sha256(model).hexdigest(),
        "size_bytes": len(model),
        "imported_at": metadata.get("imported_at", ""),
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }
    manifest_bytes = json.dumps(
        manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    fd, temporary_name = tempfile.mkstemp(
        prefix=".batman-vrm-export-", suffix=".tmp", dir=destination.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w+b") as stream:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as package:
                package.writestr("manifest.json", manifest_bytes)
                package.writestr("metadata.json", metadata_bytes)
                package.writestr("avatar.vrm", model)
            stream.flush()
            os.fsync(stream.fileno())
        # Hard-link publication is atomic and fails if destination already exists.
        os.link(temporary, destination)
        temporary.unlink()
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    package_bytes = destination.read_bytes()
    return {
        "profile_id": profile_id,
        "backup_id": backup_id,
        "destination": str(destination),
        "sha256": hashlib.sha256(model).hexdigest(),
        "export_sha256": hashlib.sha256(package_bytes).hexdigest(),
        "size_bytes": len(model),
        "export_size_bytes": len(package_bytes),
    }


def restore_retained_avatar_backup(
    profile_id: str,
    backup_id: str,
    *,
    avatar_store,
    active_profile_ids: Iterable[str],
) -> dict:
    """Restore only when the original assistant identity is active again."""
    if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
        raise AvatarModelRestoreError("Invalid original assistant profile identity")
    _validate_backup_id(backup_id)
    if isinstance(active_profile_ids, (str, bytes)):
        raise ValueError("Active assistant identities must be an iterable of profile IDs")
    active = set(active_profile_ids)
    if any(not isinstance(item, str) or not PROFILE_ID.fullmatch(item) for item in active):
        raise ValueError("Active assistant registry contains an invalid profile identity")
    if profile_id not in active:
        raise AvatarModelRestoreError(
            "The original assistant identity must be restored before its VRM backup can be applied"
        )
    backup_root = _archive_root(avatar_store)
    if backup_root is None:
        raise AvatarModelRestoreError("No retained avatar backup archive is available")
    _owned_backup(backup_root, profile_id, backup_id)
    # The existing restore service also checks the store allowlist and metadata owner.
    return restore_avatar_model_backup(
        profile_id, backup_id, avatar_store=avatar_store
    )


__all__ = [
    "list_retained_avatar_backups",
    "export_retained_avatar_backup",
    "restore_retained_avatar_backup",
]
