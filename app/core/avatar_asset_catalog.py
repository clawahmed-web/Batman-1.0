"""Safe, profile-scoped catalog for locally installed avatar accessory assets.

The catalog records provenance and compatibility metadata. It does not execute scripts,
fetch remote assets, or claim that arbitrary glTF accessories can be attached to every VRM.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

ASSET_ID = re.compile(r"[a-z][a-z0-9_-]{0,47}")
PROFILE_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
CATEGORIES = frozenset({"hair", "outfit"})
MAX_ASSET_BYTES = 20 * 1024 * 1024
MAX_MANIFEST_BYTES = 128 * 1024


class AvatarAssetCatalog:
    """Stores verified local GLB accessory files and explicit license metadata."""

    def __init__(self, root, allowed_profiles):
        self.root = Path(root).expanduser().resolve()
        self.allowed_profiles = frozenset(allowed_profiles)
        if not self.allowed_profiles or any(
            not isinstance(item, str) or not PROFILE_ID.fullmatch(item)
            for item in self.allowed_profiles
        ):
            raise ValueError("Invalid assistant profile registry")

    def _profile_dir(self, profile_id):
        if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
            raise ValueError("Invalid assistant profile ID")
        if profile_id not in self.allowed_profiles:
            raise ValueError("Unknown assistant profile")
        return self.root / profile_id

    @staticmethod
    def _validate_glb(data):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise ValueError("Accessory asset must be bytes")
        data = bytes(data)
        if len(data) < 20 or len(data) > MAX_ASSET_BYTES:
            raise ValueError("Accessory asset size is outside the allowed range")
        if data[:4] != b"glTF":
            raise ValueError("Accessory must be a binary glTF file")
        import struct
        version, declared_length = struct.unpack_from("<II", data, 4)
        if version != 2 or declared_length != len(data):
            raise ValueError("Invalid accessory GLB header")
        offset = 12
        json_chunk = None
        index = 0
        while offset < len(data):
            if offset + 8 > len(data):
                raise ValueError("Truncated accessory GLB chunk")
            length, kind = struct.unpack_from("<II", data, offset)
            offset += 8
            end = offset + length
            if end > len(data):
                raise ValueError("Accessory GLB chunk exceeds file boundary")
            if index == 0:
                if kind != 0x4E4F534A:
                    raise ValueError("Accessory GLB JSON chunk must be first")
                try:
                    json_chunk = json.loads(data[offset:end].decode("utf-8").rstrip(" \t\r\n\x00"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError("Invalid accessory glTF JSON") from exc
            offset = end
            index += 1
        if not isinstance(json_chunk, dict) or not isinstance(json_chunk.get("asset"), dict):
            raise ValueError("Accessory glTF asset metadata is missing")
        if json_chunk["asset"].get("version") != "2.0":
            raise ValueError("Accessory must use glTF 2.0")
        for collection in ("buffers", "images"):
            for entry in json_chunk.get(collection, []) or []:
                if not isinstance(entry, dict):
                    raise ValueError("Invalid accessory resource entry")
                uri = entry.get("uri")
                if uri and not str(uri).startswith("data:"):
                    raise ValueError("External resource URLs are forbidden")
        if not json_chunk.get("meshes"):
            raise ValueError("Accessory must contain at least one mesh")
        return data

    @staticmethod
    def _validate_metadata(asset_id, category, license_name, attribution, source_url, compatible_model_sha256):
        if not isinstance(asset_id, str) or not ASSET_ID.fullmatch(asset_id):
            raise ValueError("Invalid accessory asset ID")
        if category not in CATEGORIES:
            raise ValueError("Accessory category must be hair or outfit")
        if not isinstance(license_name, str) or not license_name.strip() or len(license_name) > 120:
            raise ValueError("Explicit license name is required")
        if not isinstance(attribution, str) or len(attribution) > 500:
            raise ValueError("Invalid attribution")
        if source_url:
            parsed = urlparse(source_url)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("Source URL must use HTTPS")
        if compatible_model_sha256 is not None and (
            not isinstance(compatible_model_sha256, str)
            or not re.fullmatch(r"[a-f0-9]{64}", compatible_model_sha256)
        ):
            raise ValueError("Invalid compatible model SHA-256")

    def install(self, profile_id, asset_id, category, data, *, license_name,
                attribution="", source_url="", compatible_model_sha256=None):
        directory = self._profile_dir(profile_id)
        self._validate_metadata(asset_id, category, license_name, attribution,
                                source_url, compatible_model_sha256)
        payload = self._validate_glb(data)
        directory.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(payload).hexdigest()
        record = {
            "profile_id": profile_id,
            "asset_id": asset_id,
            "category": category,
            "file_name": asset_id + ".glb",
            "size_bytes": len(payload),
            "sha256": digest,
            "license": license_name.strip(),
            "attribution": attribution.strip(),
            "source_url": source_url.strip(),
            "compatible_model_sha256": compatible_model_sha256,
            "attachment_status": "catalogued_not_attached",
        }
        target = directory / (asset_id + ".glb")
        manifest = directory / (asset_id + ".json")
        for path in (target, manifest):
            if path.is_symlink():
                raise ValueError("Accessory catalog path cannot be a symlink")
        fd, temporary = tempfile.mkstemp(prefix=".asset-", dir=directory)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            manifest.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return record

    def list_assets(self, profile_id, category=None):
        directory = self._profile_dir(profile_id)
        if category is not None and category not in CATEGORIES:
            raise ValueError("Invalid accessory category")
        if not directory.exists():
            return []
        records = []
        for manifest in sorted(directory.glob("*.json")):
            if manifest.is_symlink() or manifest.stat().st_size > MAX_MANIFEST_BYTES:
                raise ValueError("Unsafe accessory manifest")
            record = json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(record, dict) or record.get("profile_id") != profile_id:
                raise ValueError("Accessory manifest ownership mismatch")
            if category is None or record.get("category") == category:
                asset_path = directory / record.get("file_name", "")
                if asset_path.is_symlink() or not asset_path.is_file():
                    raise ValueError("Accessory asset file is missing or unsafe")
                payload = asset_path.read_bytes()
                if hashlib.sha256(payload).hexdigest() != record.get("sha256"):
                    raise ValueError("Accessory asset integrity check failed")
                records.append(record)
        return records

    def remove(self, profile_id, asset_id):
        directory = self._profile_dir(profile_id)
        if not isinstance(asset_id, str) or not ASSET_ID.fullmatch(asset_id):
            raise ValueError("Invalid accessory asset ID")
        manifest = directory / (asset_id + ".json")
        asset = directory / (asset_id + ".glb")
        for path in (manifest, asset):
            if path.is_symlink():
                raise ValueError("Accessory catalog path cannot be a symlink")
        existed = manifest.is_file() or asset.is_file()
        for path in (manifest, asset):
            if path.is_file():
                path.unlink()
        return existed
