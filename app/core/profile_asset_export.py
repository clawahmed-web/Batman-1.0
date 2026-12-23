"""Explicit, type-aware export for user-owned assistant profile assets.

Only saved Persona records and validated per-assistant VRM models are supported.
The profile registry, avatar appearance preferences, credentials, arbitrary config
files and accessory catalog are intentionally excluded from generic export.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable


class ProfileAssetExportError(RuntimeError):
    """A selected profile asset could not be exported safely."""


@dataclass(frozen=True)
class ProfileAssetExportResult:
    asset_type: str
    asset_id: str
    destination: str
    bytes_written: int
    sha256: str


def _reject_symlink_components(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ProfileAssetExportError("Could not inspect an export path component") from exc
        if stat.S_ISLNK(info.st_mode):
            raise ProfileAssetExportError("Profile asset export cannot traverse symbolic links")


def _within(root: Path, item: Path) -> bool:
    return root == item or root in item.parents


def _publish_new_file(destination: Path, payload: bytes) -> None:
    """Atomically publish bytes without ever replacing an existing destination."""
    descriptor, name = tempfile.mkstemp(prefix=".batman-profile-export-", suffix=".tmp",
                                        dir=destination.parent)
    staging = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(staging, destination)
        except FileExistsError as exc:
            raise ProfileAssetExportError(
                "Export destination already exists; no file was overwritten"
            ) from exc
        except OSError as exc:
            raise ProfileAssetExportError(
                "Filesystem cannot safely publish the export without replacement"
            ) from exc
        try:
            directory_fd = os.open(destination.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            # Windows does not provide portable directory fsync semantics.
            pass
    finally:
        try:
            staging.unlink()
        except FileNotFoundError:
            pass


def _validate_destination(destination, *, suffix: str, managed_root: Path) -> Path:
    raw = Path(destination).expanduser()
    if not raw.is_absolute() or ".." in raw.parts:
        raise ValueError("Export destination must be an absolute path without parent traversal")
    target = Path(os.path.abspath(raw))
    if target.suffix.casefold() != suffix:
        raise ValueError(f"Export destination must use the {suffix} extension")
    _reject_symlink_components(target.parent)
    _reject_symlink_components(managed_root)
    if not target.parent.exists() or not target.parent.is_dir():
        raise ProfileAssetExportError("Choose an existing destination folder")
    if _within(managed_root, target):
        raise ProfileAssetExportError("Exports must be saved outside BATMAN's managed asset storage")
    try:
        target.lstat()
    except FileNotFoundError:
        pass
    else:
        raise ProfileAssetExportError("Export destination already exists; choose a new filename")
    return target


def export_saved_persona(
    persona_id: str,
    destination,
    *,
    persona_getter: Callable | None = None,
    managed_root=None,
) -> ProfileAssetExportResult:
    """Export exactly one validated user-saved Persona as a portable JSON file."""
    if not isinstance(persona_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", persona_id):
        raise ValueError("Invalid saved Persona identity")
    if persona_getter is None:
        from core.persona_library import get_saved_persona
        persona_getter = get_saved_persona
    if managed_root is None:
        from core.paths import config_dir
        managed_root = config_dir()
    root = Path(os.path.abspath(Path(managed_root).expanduser()))
    target = _validate_destination(destination, suffix=".json", managed_root=root)

    try:
        persona = persona_getter(persona_id)
        record = asdict(persona)
    except (KeyError, OSError, ValueError, TypeError) as exc:
        raise ProfileAssetExportError("The selected saved Persona could not be read safely") from exc
    expected = {"id", "name", "instructions", "description", "source_preset_id"}
    if (
        not isinstance(record, dict)
        or set(record) != expected
        or record.get("id") != persona_id
        or not isinstance(record.get("name"), str)
        or not 1 <= len(record["name"].strip()) <= 64
        or not isinstance(record.get("instructions"), str)
        or not 1 <= len(record["instructions"].strip()) <= 4000
        or not isinstance(record.get("description"), str)
        or len(record["description"]) > 240
        or not isinstance(record.get("source_preset_id"), str)
        or len(record["source_preset_id"]) > 64
        or (record["source_preset_id"] and not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", record["source_preset_id"]))
    ):
        raise ProfileAssetExportError("Saved Persona identity or schema validation failed")
    payload = json.dumps(
        {"format": "batman.saved-persona.v1", "persona": record},
        ensure_ascii=False, sort_keys=True, indent=2,
    ).encode("utf-8")
    _publish_new_file(target, payload)
    return ProfileAssetExportResult(
        "persona", persona_id, str(target), len(payload), hashlib.sha256(payload).hexdigest()
    )


def export_avatar_model(
    profile_id: str,
    destination,
    *,
    avatar_store=None,
    managed_root=None,
) -> ProfileAssetExportResult:
    """Export one installed VRM after model, owner metadata and digest validation."""
    if not isinstance(profile_id, str) or not profile_id:
        raise ValueError("Invalid assistant profile identity")
    if avatar_store is None:
        from core.avatar_model_store import AvatarModelStore
        avatar_store = AvatarModelStore()
    root = Path(os.path.abspath(Path(avatar_store.root).expanduser()))
    if managed_root is None:
        managed_root = root.parent.parent
    managed_root = Path(os.path.abspath(Path(managed_root).expanduser()))
    target = _validate_destination(destination, suffix=".vrm", managed_root=managed_root)

    try:
        model_path = Path(avatar_store.path_for(profile_id))
        metadata_path = Path(avatar_store.metadata_path_for(profile_id))
        _reject_symlink_components(root)
        _reject_symlink_components(model_path)
        _reject_symlink_components(metadata_path)
        model_info = model_path.lstat()
        metadata_info = metadata_path.lstat()
        if not stat.S_ISREG(model_info.st_mode) or not stat.S_ISREG(metadata_info.st_mode):
            raise ProfileAssetExportError("Avatar model and metadata must be regular files")
        metadata = avatar_store.metadata(profile_id)
        if not isinstance(metadata, dict) or metadata.get("profile_id") != profile_id:
            raise ProfileAssetExportError("Avatar model ownership metadata is invalid")
        data = avatar_store.load(profile_id)
        if not isinstance(data, bytes) or not data:
            raise ProfileAssetExportError("No validated avatar model is installed for this assistant")
        digest = hashlib.sha256(data).hexdigest()
        if metadata.get("sha256") != digest or metadata.get("size_bytes") != len(data):
            raise ProfileAssetExportError("Avatar model integrity metadata does not match its contents")
    except ProfileAssetExportError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ProfileAssetExportError("The selected assistant avatar model could not be validated") from exc

    _publish_new_file(target, data)
    return ProfileAssetExportResult("avatar_model", profile_id, str(target), len(data), digest)


__all__ = [
    "ProfileAssetExportError",
    "ProfileAssetExportResult",
    "export_saved_persona",
    "export_avatar_model",
]
