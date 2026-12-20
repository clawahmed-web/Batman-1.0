"""Per-assistant VRM model storage with strict GLB/VRM validation."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import tempfile
from datetime import datetime, timezone
from pathlib import Path


PROFILE_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
DEFAULT_PROFILES = frozenset({"jarvis", "edith", "friday", "ultron", "vision", "karen"})
MAX_VRM_BYTES = 40 * 1024 * 1024
MAX_HUD_SELECTION_BYTES = 4096
_JSON_CHUNK = 0x4E4F534A
_BIN_CHUNK = 0x004E4942


class AvatarModelStore:
    """Stores one validated VRM file per assistant; no shared model state."""

    def __init__(self, root=None, allowed_profiles=None):
        if root is None:
            from core.paths import config_dir
            root = config_dir() / "avatars" / "models"
        self.root = Path(os.path.abspath(Path(root).expanduser()))
        if allowed_profiles is None:
            from core.assistant_profiles import initialize_profiles
            allowed_profiles = initialize_profiles().keys()
        self.allowed_profiles = frozenset(allowed_profiles)
        if not self.allowed_profiles or any(
            not isinstance(value, str) or not PROFILE_ID.fullmatch(value)
            for value in self.allowed_profiles
        ):
            raise ValueError("Invalid assistant profile registry")

    def profile_dir(self, profile_id: str) -> Path:
        if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
            raise ValueError("Invalid assistant profile ID")
        if profile_id not in self.allowed_profiles:
            raise ValueError("Unknown assistant profile")
        return self.root / profile_id

    def path_for(self, profile_id: str) -> Path:
        return self.profile_dir(profile_id) / "avatar.vrm"

    def metadata_path_for(self, profile_id: str) -> Path:
        return self.profile_dir(profile_id) / "metadata.json"

    @staticmethod
    def validate_vrm(data: bytes) -> dict:
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise ValueError("VRM input must be bytes")
        data = bytes(data)
        if len(data) < 20 or len(data) > MAX_VRM_BYTES:
            raise ValueError("VRM file size is outside the allowed range")
        if data[:4] != b"glTF":
            raise ValueError("File is not a binary glTF/VRM")
        version, declared_length = struct.unpack_from("<II", data, 4)
        if version != 2 or declared_length != len(data):
            raise ValueError("Invalid GLB version or declared file length")

        offset = 12
        document = None
        binary_length = 0
        chunk_index = 0
        while offset < len(data):
            if offset + 8 > len(data):
                raise ValueError("Truncated GLB chunk header")
            chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
            offset += 8
            end = offset + chunk_length
            if end > len(data):
                raise ValueError("GLB chunk exceeds file boundary")
            chunk = data[offset:end]
            if chunk_index == 0:
                if chunk_type != _JSON_CHUNK:
                    raise ValueError("GLB JSON chunk must be first")
                try:
                    document = json.loads(chunk.decode("utf-8").rstrip(" \t\r\n\x00"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError("VRM JSON document is invalid") from exc
            elif chunk_type == _BIN_CHUNK:
                binary_length = max(binary_length, chunk_length)
            offset = end
            chunk_index += 1
        if document is None or not isinstance(document, dict):
            raise ValueError("VRM has no valid glTF document")
        asset = document.get("asset")
        if not isinstance(asset, dict) or asset.get("version") != "2.0":
            raise ValueError("VRM must use glTF 2.0")
        for key in ("nodes", "meshes", "skins"):
            if not isinstance(document.get(key), list) or not document[key]:
                raise ValueError(f"VRM is missing its humanoid {key}")

        extensions = document.get("extensions")
        if not isinstance(extensions, dict):
            raise ValueError("VRM extension metadata is missing")
        used = set(document.get("extensionsUsed") or [])
        vrm_extension = next(
            (
                name for name in ("VRMC_vrm", "VRM")
                if name in extensions and (not used or name in used)
            ),
            None,
        )
        if vrm_extension is None or not isinstance(extensions[vrm_extension], dict):
            raise ValueError("File does not contain a supported VRM extension")

        buffers = document.get("buffers") or []
        for buffer in buffers:
            if not isinstance(buffer, dict):
                raise ValueError("Invalid glTF buffer entry")
            uri = buffer.get("uri")
            if uri and not str(uri).startswith("data:"):
                raise ValueError("External buffer URLs are not allowed in imported VRM files")
            if not uri and int(buffer.get("byteLength", 0)) > binary_length:
                raise ValueError("VRM binary buffer is incomplete")
        for image in document.get("images") or []:
            if not isinstance(image, dict):
                raise ValueError("Invalid glTF image entry")
            uri = image.get("uri")
            if uri and not str(uri).startswith("data:"):
                raise ValueError("External image URLs are not allowed in imported VRM files")

        return {
            "gltf_version": "2.0",
            "vrm_extension": vrm_extension,
            "node_count": len(document["nodes"]),
            "mesh_count": len(document["meshes"]),
            "skin_count": len(document["skins"]),
        }

    def save(self, profile_id: str, data: bytes) -> dict:
        profile_dir = self.profile_dir(profile_id)
        details = self.validate_vrm(data)
        digest = hashlib.sha256(data).hexdigest()
        metadata = {
            "profile_id": profile_id,
            "file_name": "avatar.vrm",
            "size_bytes": len(data),
            "sha256": digest,
            "imported_at": datetime.now(timezone.utc).isoformat(),
            **details,
        }
        self.root.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=f".{profile_id}-", dir=self.root))
        backup = self.root / f".{profile_id}.backup"
        try:
            (stage / "avatar.vrm").write_bytes(data)
            (stage / "metadata.json").write_text(
                json.dumps(metadata, ensure_ascii=False, sort_keys=True),
                encoding="utf-8",
            )
            if backup.is_symlink() or backup.is_file():
                backup.unlink()
            elif backup.exists():
                shutil.rmtree(backup)
            had_profile = profile_dir.exists() or profile_dir.is_symlink()
            if had_profile:
                os.replace(profile_dir, backup)
            try:
                os.replace(stage, profile_dir)
            except Exception:
                if had_profile and backup.exists() and not profile_dir.exists():
                    os.replace(backup, profile_dir)
                raise
            if backup.is_symlink() or backup.is_file():
                backup.unlink()
            elif backup.exists():
                shutil.rmtree(backup)
        finally:
            if stage.exists():
                shutil.rmtree(stage, ignore_errors=True)
        return metadata

    def load(self, profile_id: str) -> bytes | None:
        path = self.path_for(profile_id)
        if not path.is_file():
            return None
        data = path.read_bytes()
        self.validate_vrm(data)
        return data

    def metadata(self, profile_id: str) -> dict | None:
        path = self.metadata_path_for(profile_id)
        if not path.is_file():
            return None
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or value.get("profile_id") != profile_id:
            raise ValueError("Avatar model metadata ownership mismatch")
        if not self.path_for(profile_id).is_file():
            return None
        return value

    def delete(self, profile_id: str) -> bool:
        profile_dir = self.profile_dir(profile_id)
        existed = profile_dir.exists() or profile_dir.is_symlink()
        if existed:
            if profile_dir.is_symlink() or profile_dir.is_file():
                profile_dir.unlink()
            else:
                shutil.rmtree(profile_dir)
        self.set_hud_enabled(profile_id, False)
        return existed


    @property
    def hud_selection_path(self) -> Path:
        return self.root / "hud_selection.json"

    def _read_hud_selection(self) -> dict:
        path = self.hud_selection_path
        if path.is_symlink():
            raise ValueError("Avatar HUD selection file is not a regular file")
        if not path.exists():
            return {}
        if not path.is_file():
            raise ValueError("Avatar HUD selection file is not a regular file")
        if path.stat().st_size > MAX_HUD_SELECTION_BYTES:
            raise ValueError("Avatar HUD selection file exceeds the size limit")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Avatar HUD selection file is unreadable") from exc
        if not isinstance(value, dict):
            raise ValueError("Avatar HUD selection must be a profile map")
        if any(
            profile_id not in self.allowed_profiles or type(enabled) is not bool
            for profile_id, enabled in value.items()
        ):
            raise ValueError("Avatar HUD selection contains invalid profile data")
        return {profile_id: True for profile_id, enabled in value.items() if enabled}

    def hud_enabled(self, profile_id: str) -> bool:
        self.profile_dir(profile_id)
        return bool(self._read_hud_selection().get(profile_id, False))

    def set_hud_enabled(self, profile_id: str, enabled: bool) -> None:
        self.profile_dir(profile_id)
        if type(enabled) is not bool:
            raise ValueError("Avatar HUD preference must be boolean")
        selection = self._read_hud_selection()
        if enabled:
            if not self.has_model(profile_id):
                raise ValueError("Import a VRM for this assistant before selecting it for the HUD")
            selection[profile_id] = True
        else:
            selection.pop(profile_id, None)
        self.root.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".hud-selection-", dir=self.root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(selection, stream, ensure_ascii=False, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.hud_selection_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def has_model(self, profile_id: str) -> bool:
        return self.path_for(profile_id).is_file()
