"""Verified, non-destructive migration of a managed BATMAN storage root."""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import stat
from dataclasses import dataclass, replace
from pathlib import Path


class StorageMigrationError(RuntimeError):
    """A storage root could not be copied and safely activated."""


@dataclass(frozen=True)
class StorageMigrationResult:
    storage_kind: str
    old_root: str
    new_root: str
    files_copied: int
    bytes_copied: int
    switched: bool
    source_retained: bool


class StorageMigrationService:
    """Copy, verify, then switch a configured root without deleting the source.

    The destination must not exist. A complete copy is staged beside it and
    renamed into place only after every file passes size and SHA-256 checks.
    Settings are switched only after that rename succeeds. The old root is
    always retained for explicit user cleanup after acceptance.
    """

    _FIELDS = {
        "conversations": "conversation_root",
        "archive": "archive_root",
        "backups": "backup_root",
    }

    def __init__(self, settings_store, *, safety_margin_bytes: int = 64 * 1024 * 1024):
        if not callable(getattr(settings_store, "load", None)) or not callable(
            getattr(settings_store, "save", None)
        ):
            raise ValueError("settings_store must provide load and save")
        if type(safety_margin_bytes) is not int or safety_margin_bytes < 0:
            raise ValueError("safety_margin_bytes must be a non-negative integer")
        self._settings_store = settings_store
        self._safety_margin = safety_margin_bytes

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        if os.name == "nt":
            return
        descriptor = None
        try:
            descriptor = os.open(directory, os.O_RDONLY)
            os.fsync(descriptor)
        except OSError:
            pass
        finally:
            if descriptor is not None:
                os.close(descriptor)

    @staticmethod
    def _digest(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _is_within(parent: Path, child: Path) -> bool:
        return parent == child or parent in child.parents

    @staticmethod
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
                raise StorageMigrationError("Could not inspect a storage path component") from exc
            if stat.S_ISLNK(info.st_mode):
                raise StorageMigrationError("Storage paths cannot traverse symbolic links")

    @staticmethod
    def _scan(source: Path):
        if not source.exists():
            return [], 0
        if source.is_symlink() or not source.is_dir():
            raise StorageMigrationError("Source must be a real directory, not a symbolic link")
        files = []
        total = 0

        def fail_scan(error):
            raise StorageMigrationError("Could not scan the complete source directory") from error

        for current, dirs, names in os.walk(
            source, topdown=True, followlinks=False, onerror=fail_scan
        ):
            current_path = Path(current)
            safe_dirs = []
            for name in dirs:
                item = current_path / name
                if item.is_symlink():
                    raise StorageMigrationError("Symbolic-link directories are not migrated")
                safe_dirs.append(name)
            dirs[:] = safe_dirs
            for name in names:
                item = current_path / name
                try:
                    info = item.lstat()
                except OSError as exc:
                    raise StorageMigrationError("Could not inspect a source file") from exc
                if item.is_symlink() or not item.is_file():
                    raise StorageMigrationError("Only regular files can be migrated safely")
                files.append((item, item.relative_to(source), info.st_size, info.st_mtime_ns))
                total += info.st_size
        return files, total

    def migrate(
        self,
        storage_kind: str,
        destination: str | os.PathLike[str],
        *,
        settings_override=None,
    ) -> StorageMigrationResult:
        if storage_kind not in self._FIELDS:
            raise ValueError("storage_kind must be conversations, archive, or backups")
        settings = self._settings_store.load()
        if settings is None:
            raise StorageMigrationError("Storage settings have not been configured")
        field = self._FIELDS[storage_kind]
        old_value = getattr(settings, field)
        if old_value is None:
            raise StorageMigrationError("The selected storage category has no configured source")
        source = Path(old_value).expanduser()
        raw_target = Path(destination).expanduser()
        if not raw_target.is_absolute() or ".." in raw_target.parts:
            raise ValueError("Destination must be an absolute path without parent traversal")
        target = raw_target
        if source.is_symlink() or ".." in source.parts:
            raise StorageMigrationError("Configured source path is unsafe")
        self._reject_symlink_components(source)
        self._reject_symlink_components(target)
        if target == Path(target.anchor):
            raise ValueError("Destination must be a non-root absolute directory")
        target_parent = target.parent
        if source == target or self._is_within(source, target) or self._is_within(target, source):
            raise StorageMigrationError("Source and destination must be separate, non-overlapping paths")
        for other_field in self._FIELDS.values():
            if other_field == field:
                continue
            other_value = getattr(settings, other_field)
            if other_value is None:
                continue
            other = Path(other_value).expanduser().resolve(strict=False)
            if target == other or self._is_within(target, other) or self._is_within(other, target):
                raise StorageMigrationError("Destination overlaps another managed storage category")
        if settings_override is not None:
            if type(settings_override) is not type(settings):
                raise StorageMigrationError("Replacement settings have an invalid type")
            for other_field in self._FIELDS.values():
                if other_field != field and getattr(settings_override, other_field) != getattr(settings, other_field):
                    raise StorageMigrationError("Migrate only one storage location at a time")
            override_path = Path(getattr(settings_override, field)).expanduser()
            if override_path != target:
                raise StorageMigrationError("Replacement settings do not match the verified destination")
        if target.exists() or target.is_symlink():
            raise StorageMigrationError("Destination already exists; choose a new empty path")
        if not target_parent.exists() or not target_parent.is_dir():
            raise StorageMigrationError("Destination parent directory must already exist")
        if target_parent.is_symlink():
            raise StorageMigrationError("Destination parent cannot be a symbolic link")

        files, total_bytes = self._scan(source)
        quota_field = {
            "conversations": "conversation_quota_bytes",
            "archive": "archive_quota_bytes",
            "backups": "backup_quota_bytes",
        }[storage_kind]
        quota_settings = settings_override if settings_override is not None else settings
        destination_quota = getattr(quota_settings, quota_field)
        if destination_quota is not None and total_bytes > destination_quota:
            raise StorageMigrationError(
                f"Destination quota is too small: need {total_bytes} bytes, "
                f"configured limit is {destination_quota}"
            )
        try:
            free_bytes = shutil.disk_usage(target_parent).free
        except OSError as exc:
            raise StorageMigrationError("Could not check destination free space") from exc
        required = total_bytes + self._safety_margin
        if free_bytes < required:
            raise StorageMigrationError(
                f"Insufficient destination space: need {required} bytes, have {free_bytes}"
            )

        staging = None
        copied = 0
        copied_bytes = 0
        try:
            staging = Path(tempfile.mkdtemp(prefix=".batman-storage-migration-", dir=target_parent))
            for source_file, relative, original_size, original_mtime in files:
                destination_file = staging / relative
                destination_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_file, destination_file)
                after = source_file.stat()
                if after.st_size != original_size or after.st_mtime_ns != original_mtime:
                    raise StorageMigrationError("A source file changed during migration")
                if destination_file.stat().st_size != original_size:
                    raise StorageMigrationError("A copied file failed its size check")
                with destination_file.open("rb") as copied_file:
                    os.fsync(copied_file.fileno())
                source_digest = self._digest(source_file)
                destination_digest = self._digest(destination_file)
                after_hash = source_file.stat()
                if (
                    source_digest != destination_digest
                    or after_hash.st_size != original_size
                    or after_hash.st_mtime_ns != original_mtime
                ):
                    raise StorageMigrationError("A copied file failed its SHA-256/stability check")
                copied += 1
                copied_bytes += original_size

            if copied != len(files) or copied_bytes != total_bytes:
                raise StorageMigrationError("Migration inventory did not match copied data")
            directories = [path for path in staging.rglob("*") if path.is_dir()]
            for directory in sorted(directories, key=lambda item: len(item.parts), reverse=True):
                self._fsync_directory(directory)
            self._fsync_directory(staging)
            os.replace(staging, target)
            staging = None
            self._fsync_directory(target_parent)

            updated = (
                settings_override
                if settings_override is not None
                else replace(settings, **{field: str(target)})
            )
            try:
                self._settings_store.save(updated)
            except Exception as exc:
                raise StorageMigrationError(
                    "Verified copy exists at " + str(target)
                    + ", but settings were not switched; the old location remains active "
                    "and the source folder was retained."
                ) from exc

            return StorageMigrationResult(
                storage_kind=storage_kind,
                old_root=str(source),
                new_root=str(target),
                files_copied=copied,
                bytes_copied=copied_bytes,
                switched=True,
                source_retained=source.exists(),
            )
        except StorageMigrationError:
            raise
        except OSError as exc:
            raise StorageMigrationError("Storage migration failed before activation") from exc
        finally:
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)
