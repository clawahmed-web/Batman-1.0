"""Verified, non-destructive migration of a managed BATMAN storage root."""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import stat
import json
import re
import uuid
from datetime import datetime, timezone
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath, PureWindowsPath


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
    manifest_id: str | None = None
    manifest_error: str | None = None


@dataclass(frozen=True)
class StorageRecoveryResult:
    status: str
    manifest_id: str | None = None
    manifest_error: str | None = None
    journal_error: str | None = None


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

    @property
    def _recovery_directory(self) -> Path:
        settings_path = getattr(self._settings_store, "path", None)
        if settings_path is None:
            raise StorageMigrationError("Settings store does not expose a recovery-journal location")
        return Path(settings_path).expanduser().absolute().parent / ".batman-migration-recovery"

    def _write_recovery_record(self, storage_kind: str, source: Path, target: Path) -> str:
        directory = self._recovery_directory
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.is_symlink():
            raise StorageMigrationError("Migration recovery journal directory is unsafe")
        files, total = self._scan(target)
        inventory = [
            {
                "path": relative.as_posix(),
                "size": size,
                "mtime_ns": mtime,
                "sha256": self._digest(path),
            }
            for path, relative, size, mtime in files
        ]
        try:
            os.chmod(directory, 0o700)
        except OSError:
            pass
        recovery_id = uuid.uuid4().hex
        record = {
            "schema_version": 1,
            "recovery_id": recovery_id,
            "storage_kind": storage_kind,
            "source": str(source),
            "destination": str(target),
            "files": inventory,
            "total_bytes": total,
        }
        payload = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
        temporary = directory / (".pending-" + recovery_id + ".tmp")
        final = directory / (recovery_id + ".json")
        try:
            with temporary.open("x", encoding="utf-8") as handle:
                try:
                    os.chmod(temporary, 0o600)
                except OSError:
                    pass
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                # Atomic publication that refuses to replace an existing record.
                os.link(temporary, final)
            except FileExistsError as exc:
                raise StorageMigrationError("Migration recovery record ID already exists") from exc
            temporary.unlink()
            self._fsync_directory(directory)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        return recovery_id

    def _verify_recovery_source_unchanged(self, record: dict, source: Path) -> None:
        """Refuse activation when the still-active source changed after the copy was made."""
        source_identity = self._recovery_directory_tree_identity(source)
        files, total = self._scan(source)
        self._assert_recovery_directory_tree_identity(source, source_identity)
        expected = {item["path"]: item for item in record["files"]}
        if len(files) != len(expected) or total != record["total_bytes"]:
            raise StorageMigrationError(
                "Original source changed after the interrupted migration; activation is blocked"
            )
        for path, relative, size, mtime in files:
            item = expected.get(relative.as_posix())
            if item is None or item["size"] != size or item["mtime_ns"] != mtime:
                raise StorageMigrationError(
                    "Original source changed after the interrupted migration; activation is blocked"
                )
            digest = self._digest_recovery_source_file(path, size, mtime)
            if digest != item["sha256"]:
                raise StorageMigrationError(
                    "Original source changed while recovery was being verified; activation is blocked"
                )
        self._assert_recovery_directory_tree_identity(source, source_identity)

    def list_pending_recoveries(self) -> tuple[dict, ...]:
        """List verified-copy recovery records without modifying any managed data."""
        directory = self._recovery_directory
        try:
            directory.lstat()
        except FileNotFoundError:
            return ()
        except OSError as exc:
            raise StorageMigrationError("Migration recovery journal directory cannot be inspected") from exc
        if directory.is_symlink() or not directory.is_dir():
            raise StorageMigrationError("Migration recovery journal directory is unsafe")
        results = []
        settings = self._settings_store.load()
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink() or not re.fullmatch(r"[a-f0-9]{32}\.json", path.name):
                continue
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise StorageMigrationError("A migration recovery record is unreadable") from exc
            if (
                not isinstance(record, dict)
                or set(record) != {
                    "schema_version", "recovery_id", "storage_kind",
                    "source", "destination", "files", "total_bytes",
                }
                or record.get("schema_version") != 1
                or record.get("recovery_id") != path.stem
                or record.get("storage_kind") not in self._FIELDS
                or not isinstance(record.get("source"), str)
                or not isinstance(record.get("destination"), str)
                or not isinstance(record.get("files"), list)
                or type(record.get("total_bytes")) is not int
                or record.get("total_bytes") < 0
            ):
                raise StorageMigrationError("A migration recovery record has an invalid identity")
            destination_verified = False
            verification_error = None
            source_files = None
            source_bytes = None
            source_verified = False
            destination_files = len(record.get("files", []))
            destination_bytes = record.get("total_bytes", 0)
            try:
                source_root, destination_root = self._verify_recovery_destination(record)
                destination_verified = True
                source_inventory, source_total = self._scan(source_root)
                source_files = len(source_inventory)
                source_bytes = source_total
                self._verify_recovery_source_unchanged(record, source_root)
                source_verified = True
            except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
                verification_error = str(exc)
            field = self._FIELDS[record["storage_kind"]]
            active_root = getattr(settings, field) if settings is not None else None
            destination_active = bool(
                active_root
                and Path(active_root).expanduser().absolute()
                == Path(record["destination"]).expanduser().absolute()
            )
            results.append({
                "recovery_id": path.stem,
                "storage_kind": record["storage_kind"],
                "source": record.get("source"),
                "destination": record.get("destination"),
                "files": destination_files,
                "bytes": destination_bytes,
                "source_files": source_files,
                "source_bytes": source_bytes,
                "source_verified": source_verified,
                "destination_files": destination_files,
                "destination_bytes": destination_bytes,
                "destination_verified": destination_verified,
                "destination_active": destination_active,
                "verification_error": verification_error,
            })
        return tuple(results)

    @property
    def _completed_manifest_directory(self) -> Path:
        settings_path = getattr(self._settings_store, "path", None)
        if settings_path is None:
            raise StorageMigrationError("Settings store does not expose a completed-manifest location")
        return Path(settings_path).expanduser().absolute().parent / ".batman-migration-manifests"

    def _write_completed_manifest(
        self, storage_kind: str, source: Path, target: Path,
        expected_files: list, expected_digests: dict, expected_total: int,
    ) -> str:
        """Persist an immutable audit record after a successful root switch."""
        directory = self._completed_manifest_directory
        self._reject_symlink_components(directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.is_symlink() or not directory.is_dir():
            raise StorageMigrationError("Completed migration manifest directory is unsafe")
        try:
            os.chmod(directory, 0o700)
        except OSError:
            pass
        files, total = self._scan(target)
        expected_inventory = {
            relative.as_posix(): (size, mtime)
            for _path, relative, size, mtime in expected_files
        }
        current_inventory = {
            relative.as_posix(): (size, mtime)
            for _path, relative, size, mtime in files
        }
        if total != expected_total or current_inventory != expected_inventory:
            raise StorageMigrationError(
                "Activated destination changed before its completed manifest could be recorded"
            )
        inventory = []
        for path, relative, size, mtime in files:
            digest = self._digest(path)
            after = path.stat()
            if after.st_size != size or after.st_mtime_ns != mtime:
                raise StorageMigrationError(
                    "Activated destination changed while its completed manifest was recorded"
                )
            if digest != expected_digests.get(relative.as_posix()):
                raise StorageMigrationError(
                    "Activated destination no longer matches the verified migration source"
                )
            inventory.append({
                "path": relative.as_posix(), "size": size,
                "mtime_ns": mtime, "sha256": digest,
            })
        manifest_id = uuid.uuid4().hex
        record = {
            "schema_version": 1, "manifest_id": manifest_id,
            "storage_kind": storage_kind, "source": str(source),
            "destination": str(target),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "files": inventory, "total_bytes": total,
        }
        payload = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
        temporary = directory / (".pending-" + manifest_id + ".tmp")
        final = directory / (manifest_id + ".json")
        try:
            with temporary.open("x", encoding="utf-8") as handle:
                try:
                    os.chmod(temporary, 0o600)
                except OSError:
                    pass
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                # Hard-link publication is atomic and fails if the immutable
                # manifest ID already exists; never overwrite an audit record.
                os.link(temporary, final)
            except FileExistsError as exc:
                raise StorageMigrationError(
                    "Completed migration manifest ID already exists"
                ) from exc
            temporary.unlink()
            self._fsync_directory(directory)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        return manifest_id

    def _measure_completed_manifest_root(self, root_value: str, entries: list) -> dict:
        """Compare a retained or active root to an immutable migration manifest."""
        try:
            root = Path(root_value).expanduser()
            files, total = self._scan(root)
            expected = {
                entry["path"]: (entry["size"], entry["mtime_ns"], entry["sha256"])
                for entry in entries
            }
            actual = {}
            for path, relative, size, mtime in files:
                digest = self._digest(path)
                after = path.stat()
                if after.st_size != size or after.st_mtime_ns != mtime:
                    raise StorageMigrationError("A file changed during completed-manifest audit")
                actual[relative.as_posix()] = (size, mtime, digest)
            verified = actual == expected and total == sum(item["size"] for item in entries)
            return {
                "verified": verified, "files": len(files), "bytes": total,
                "error": None if verified else "Folder contents no longer match the completed migration manifest",
            }
        except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
            return {"verified": False, "files": None, "bytes": None, "error": str(exc)}

    def list_completed_migrations(self) -> tuple[dict, ...]:
        """Return read-only audits of completed migrations; never modify managed data."""
        directory = self._completed_manifest_directory
        try:
            directory.lstat()
        except FileNotFoundError:
            return ()
        except OSError as exc:
            raise StorageMigrationError("Completed migration manifest directory cannot be inspected") from exc
        if directory.is_symlink() or not directory.is_dir():
            raise StorageMigrationError("Completed migration manifest directory is unsafe")
        results = []
        settings = self._settings_store.load()
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink() or not re.fullmatch(r"[a-f0-9]{32}\.json", path.name):
                continue
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise StorageMigrationError("A completed migration manifest is unreadable") from exc
            if (
                not isinstance(record, dict)
                or set(record) != {
                    "schema_version", "manifest_id", "storage_kind", "source",
                    "destination", "created_at", "files", "total_bytes",
                }
                or record.get("schema_version") != 1
                or record.get("manifest_id") != path.stem
                or record.get("storage_kind") not in self._FIELDS
                or not isinstance(record.get("source"), str)
                or not isinstance(record.get("destination"), str)
                or not isinstance(record.get("created_at"), str)
                or not isinstance(record.get("files"), list)
                or not Path(record.get("source", "")).is_absolute()
                or not Path(record.get("destination", "")).is_absolute()
                or Path(record.get("source", "")) == Path(record.get("destination", ""))
                or self._is_within(Path(record.get("source", "")), Path(record.get("destination", "")))
                or self._is_within(Path(record.get("destination", "")), Path(record.get("source", "")))
                or type(record.get("total_bytes")) is not int
                or record.get("total_bytes") < 0
            ):
                raise StorageMigrationError("A completed migration manifest has an invalid identity")
            seen = set()
            for entry in record["files"]:
                if (
                    not isinstance(entry, dict)
                    or set(entry) != {"path", "size", "mtime_ns", "sha256"}
                    or not isinstance(entry.get("path"), str)
                    or type(entry.get("size")) is not int
                    or entry.get("size") < 0
                    or type(entry.get("mtime_ns")) is not int
                    or not isinstance(entry.get("sha256"), str)
                    or not re.fullmatch(r"[a-f0-9]{64}", entry["sha256"])
                ):
                    raise StorageMigrationError("A completed migration manifest contains an invalid file entry")
                relative_posix = PurePosixPath(entry["path"])
                relative_windows = PureWindowsPath(entry["path"])
                if (
                    relative_posix.is_absolute() or relative_windows.is_absolute()
                    or relative_windows.drive or not relative_posix.parts
                    or any(part in ("", ".", "..") for part in relative_posix.parts)
                    or any(part in ("", ".", "..") for part in relative_windows.parts)
                    or entry["path"] in seen
                ):
                    raise StorageMigrationError("A completed migration manifest contains an unsafe or duplicate path")
                seen.add(entry["path"])
            if sum(entry["size"] for entry in record["files"]) != record["total_bytes"]:
                raise StorageMigrationError("A completed migration manifest has inconsistent byte totals")
            source_audit = self._measure_completed_manifest_root(record["source"], record["files"])
            destination_audit = self._measure_completed_manifest_root(
                record["destination"], record["files"]
            )
            field = self._FIELDS[record["storage_kind"]]
            active_root = getattr(settings, field) if settings is not None else None
            destination_active = bool(
                active_root
                and Path(active_root).expanduser().absolute()
                == Path(record["destination"]).expanduser().absolute()
            )
            results.append({
                "manifest_id": path.stem, "storage_kind": record["storage_kind"],
                "source": record["source"], "destination": record["destination"],
                "created_at": record["created_at"], "files": len(record["files"]),
                "bytes": record["total_bytes"],
                "source_verified": source_audit["verified"],
                "source_files": source_audit["files"], "source_bytes": source_audit["bytes"],
                "source_error": source_audit["error"],
                "destination_verified": destination_audit["verified"],
                "destination_files": destination_audit["files"],
                "destination_bytes": destination_audit["bytes"],
                "destination_error": destination_audit["error"],
                "destination_active": destination_active,
            })
        return tuple(results)

    def _load_recovery_record(self, recovery_id: str) -> tuple[Path, dict]:
        if not isinstance(recovery_id, str) or not re.fullmatch(r"[a-f0-9]{32}", recovery_id):
            raise ValueError("Invalid migration recovery ID")
        directory = self._recovery_directory
        if directory.is_symlink() or not directory.is_dir():
            raise StorageMigrationError("Migration recovery journal directory is unavailable")
        path = directory / (recovery_id + ".json")
        if path.is_symlink() or not path.is_file():
            raise StorageMigrationError("Migration recovery record does not exist")
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise StorageMigrationError("Migration recovery record is unreadable") from exc
        if (
            not isinstance(record, dict)
            or set(record) != {
                "schema_version", "recovery_id", "storage_kind",
                "source", "destination", "files", "total_bytes",
            }
            or record.get("schema_version") != 1
            or record.get("recovery_id") != recovery_id
            or record.get("storage_kind") not in self._FIELDS
            or not isinstance(record.get("source"), str)
            or not isinstance(record.get("destination"), str)
            or not isinstance(record.get("files"), list)
            or type(record.get("total_bytes")) is not int
            or record.get("total_bytes") < 0
        ):
            raise StorageMigrationError("Migration recovery record is invalid")
        return path, record

    def _verify_recovery_destination(self, record: dict) -> tuple[Path, Path]:
        source = Path(record["source"]).expanduser()
        target = Path(record["destination"]).expanduser()
        if (
            not source.is_absolute()
            or not target.is_absolute()
            or source == target
            or self._is_within(source, target)
            or self._is_within(target, source)
        ):
            raise StorageMigrationError("Migration recovery paths are invalid or overlapping")
        self._reject_symlink_components(source)
        self._reject_symlink_components(target)
        source_identity = self._recovery_directory_tree_identity(source)
        target_identity = self._recovery_directory_tree_identity(target)
        actual, total = self._scan(target)
        self._assert_recovery_directory_tree_identity(source, source_identity)
        self._assert_recovery_directory_tree_identity(target, target_identity)
        expected = {}
        for item in record["files"]:
            if (
                not isinstance(item, dict)
                or set(item) != {"path", "size", "mtime_ns", "sha256"}
                or not isinstance(item.get("path"), str)
                or type(item.get("size")) is not int
                or item.get("size") < 0
                or type(item.get("mtime_ns")) is not int
                or not isinstance(item.get("sha256"), str)
                or not re.fullmatch(r"[a-f0-9]{64}", item["sha256"])
            ):
                raise StorageMigrationError("Migration recovery inventory is invalid")
            relative_posix = PurePosixPath(item["path"])
            relative_windows = PureWindowsPath(item["path"])
            if (
                relative_posix.is_absolute()
                or relative_windows.is_absolute()
                or relative_windows.drive
                or not relative_posix.parts
                or any(part in ("", ".", "..") for part in relative_posix.parts)
                or any(part in ("", ".", "..") for part in relative_windows.parts)
            ):
                raise StorageMigrationError("Migration recovery inventory contains an unsafe path")
            relative = Path(*relative_posix.parts)
            if relative.as_posix() in expected:
                raise StorageMigrationError("Migration recovery inventory contains duplicate paths")
            expected[relative.as_posix()] = item
        if len(actual) != len(expected) or total != record.get("total_bytes"):
            raise StorageMigrationError("Copied folder no longer matches its recovery inventory")
        for path, relative, size, mtime in actual:
            item = expected.get(relative.as_posix())
            if (
                item is None
                or item.get("size") != size
                or item.get("mtime_ns") != mtime
                or item.get("sha256") != self._digest(path)
            ):
                raise StorageMigrationError("Copied folder changed after the failed migration")
        self._assert_recovery_directory_tree_identity(source, source_identity)
        self._assert_recovery_directory_tree_identity(target, target_identity)
        return source, target

    def _write_completed_manifest_from_recovery(self, record: dict, source: Path, target: Path) -> str:
        """Promote a verified interrupted migration into the completed audit history."""
        # Make retries idempotent if a previous attempt published the manifest
        # but could not remove the recovery journal.
        for existing in self.list_completed_migrations():
            if (
                existing["storage_kind"] == record["storage_kind"]
                and Path(existing["source"]).expanduser().absolute() == source.absolute()
                and Path(existing["destination"]).expanduser().absolute() == target.absolute()
                and existing["destination_verified"]
            ):
                return existing["manifest_id"]
        expected_files = []
        expected_digests = {}
        for entry in record["files"]:
            relative = Path(entry["path"])
            expected_files.append((
                target / relative, relative, entry["size"], entry["mtime_ns"]
            ))
            expected_digests[relative.as_posix()] = entry["sha256"]
        return self._write_completed_manifest(
            record["storage_kind"], source, target, expected_files,
            expected_digests, record["total_bytes"],
        )

    def resolve_pending_recovery(self, recovery_id: str, *, action: str) -> StorageRecoveryResult:
        """Explicitly activate a verified copy or discard it; never touches the source."""
        if action not in {"activate", "discard"}:
            raise ValueError("action must be activate or discard")
        journal, record = self._load_recovery_record(recovery_id)
        source, target = self._verify_recovery_destination(record)
        settings = self._settings_store.load()
        if settings is None:
            raise StorageMigrationError("Storage settings are unavailable")
        field = self._FIELDS[record["storage_kind"]]
        configured = Path(getattr(settings, field)).expanduser()
        if configured == target:
            # A previous activation may have committed settings but failed to
            # publish its completed manifest. Retry that audit before removing
            # the recovery journal so the operation remains recoverable.
            try:
                manifest_id = self._write_completed_manifest_from_recovery(
                    record, source, target
                )
                manifest_error = None
            except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
                manifest_id = None
                manifest_error = str(exc)
            journal_error = None
            if manifest_id:
                try:
                    journal.unlink()
                    self._fsync_directory(journal.parent)
                except OSError as exc:
                    journal_error = str(exc)
            return StorageRecoveryResult(
                "already-active", manifest_id=manifest_id,
                manifest_error=manifest_error, journal_error=journal_error,
            )
        if configured != source:
            raise StorageMigrationError("Configured storage root changed; recovery requires manual review")
        target_resolved = target.resolve(strict=False)
        for other_field in self._FIELDS.values():
            if other_field == field:
                continue
            other_value = getattr(settings, other_field)
            if other_value is None:
                continue
            other_root = Path(other_value).expanduser().resolve(strict=False)
            if (
                target_resolved == other_root
                or target_resolved in other_root.parents
                or other_root in target_resolved.parents
            ):
                raise StorageMigrationError(
                    "Recovery destination overlaps another managed storage category"
                )
        settings_path = getattr(self._settings_store, "path", None)
        if settings_path is not None:
            config_path = Path(settings_path).expanduser().resolve(strict=False)
            if (
                target_resolved == config_path
                or target_resolved in config_path.parents
                or config_path in target_resolved.parents
            ):
                raise StorageMigrationError(
                    "Recovery destination overlaps the application settings location"
                )
        if action == "activate":
            self._verify_recovery_source_unchanged(record, source)
            quota_field = {
                "conversations": "conversation_quota_bytes",
                "archive": "archive_quota_bytes",
                "backups": "backup_quota_bytes",
            }[record["storage_kind"]]
            quota = getattr(settings, quota_field)
            if quota is not None and record["total_bytes"] > quota:
                raise StorageMigrationError("Current quota is too small to activate this recovery copy")
            updated = replace(settings, **{field: str(target)})
            self._settings_store.save(updated)
            try:
                # Recheck after the settings switch as well: the source may have
                # changed between the preflight scan and committing the active root.
                self._verify_recovery_source_unchanged(record, source)
            except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
                try:
                    self._settings_store.save(settings)
                except Exception as rollback_exc:
                    raise StorageMigrationError(
                        "Original source changed during recovery activation and settings rollback failed; "
                        "both folders and the recovery journal were preserved for manual review"
                    ) from rollback_exc
                raise StorageMigrationError(
                    "Original source changed during recovery activation; original storage root was restored "
                    "and the copied folder remains pending"
                ) from exc
            try:
                manifest_id = self._write_completed_manifest_from_recovery(
                    record, source, target
                )
                manifest_error = None
            except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
                # Activation is already committed. Keep the journal so the
                # completed manifest can be retried without re-copying data.
                manifest_id = None
                manifest_error = str(exc)
            journal_error = None
            if manifest_id:
                try:
                    journal.unlink()
                    self._fsync_directory(journal.parent)
                except OSError as exc:
                    journal_error = str(exc)
            return StorageRecoveryResult(
                "activated", manifest_id=manifest_id,
                manifest_error=manifest_error, journal_error=journal_error,
            )
        else:
            # Only remove a byte-for-byte unchanged copy whose source is still active.
            shutil.rmtree(target)
            self._fsync_directory(target.parent)
            journal.unlink()
            self._fsync_directory(journal.parent)
            return StorageRecoveryResult("discarded")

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
    def _digest_recovery_source_file(path: Path, expected_size: int, expected_mtime_ns: int) -> str:
        """Hash one recovery source without following a file replaced by a symlink."""
        try:
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode):
                raise StorageMigrationError("Original source file is no longer a regular file")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags)
            try:
                opened = os.fstat(descriptor)
                identity = (before.st_dev, before.st_ino)
                opened_identity = (opened.st_dev, opened.st_ino)
                if not stat.S_ISREG(opened.st_mode) or identity != opened_identity or opened.st_size != expected_size or opened.st_mtime_ns != expected_mtime_ns:
                    raise StorageMigrationError("Original source file changed during recovery verification")
                digest = hashlib.sha256()
                while True:
                    chunk = os.read(descriptor, 1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
                after_fd = os.fstat(descriptor)
                after_path = path.lstat()
                if (
                    not stat.S_ISREG(after_fd.st_mode)
                    or not stat.S_ISREG(after_path.st_mode)
                    or (after_fd.st_dev, after_fd.st_ino) != opened_identity
                    or (after_path.st_dev, after_path.st_ino) != opened_identity
                    or after_fd.st_size != expected_size
                    or after_path.st_size != expected_size
                    or after_fd.st_mtime_ns != expected_mtime_ns
                    or after_path.st_mtime_ns != expected_mtime_ns
                ):
                    raise StorageMigrationError("Original source file changed during recovery verification")
                return digest.hexdigest()
            finally:
                os.close(descriptor)
        except StorageMigrationError:
            raise
        except OSError as exc:
            raise StorageMigrationError("Original source file became unavailable or unsafe during recovery verification") from exc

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
    def _recovery_directory_identity(path: Path) -> tuple[int, int]:
        """Capture the identity of a real directory without following its final component."""
        try:
            info = path.lstat()
        except OSError as exc:
            raise StorageMigrationError("A recovery storage folder became unavailable") from exc
        if not stat.S_ISDIR(info.st_mode):
            raise StorageMigrationError("A recovery storage folder was replaced or is not a real directory")
        return info.st_dev, info.st_ino

    def _assert_recovery_directory_identity(
        self, path: Path, expected: tuple[int, int]
    ) -> None:
        self._reject_symlink_components(path)
        if self._recovery_directory_identity(path) != expected:
            raise StorageMigrationError(
                "A recovery storage folder was replaced during verification; activation is blocked"
            )

    def _recovery_directory_tree_identity(self, root: Path) -> tuple[tuple[str, int, int], ...]:
        """Snapshot every real directory in a recovery tree without following links."""
        self._reject_symlink_components(root)
        self._recovery_directory_identity(root)
        identities = []

        def fail_scan(error):
            raise StorageMigrationError(
                "Could not inspect every directory in the recovery tree"
            ) from error

        try:
            for current, dirs, _names in os.walk(
                root, topdown=True, followlinks=False, onerror=fail_scan
            ):
                current_path = Path(current)
                info = current_path.lstat()
                if not stat.S_ISDIR(info.st_mode):
                    raise StorageMigrationError("A recovery directory changed during verification")
                relative = current_path.relative_to(root).as_posix()
                identities.append((relative, info.st_dev, info.st_ino))
                safe_dirs = []
                for name in dirs:
                    child = current_path / name
                    child_info = child.lstat()
                    if not stat.S_ISDIR(child_info.st_mode):
                        raise StorageMigrationError(
                            "A recovery directory became unsafe during verification"
                        )
                    safe_dirs.append(name)
                dirs[:] = safe_dirs
        except StorageMigrationError:
            raise
        except OSError as exc:
            raise StorageMigrationError(
                "Could not verify every recovery directory"
            ) from exc
        return tuple(sorted(identities))

    def _assert_recovery_directory_tree_identity(
        self, root: Path, expected: tuple[tuple[str, int, int], ...]
    ) -> None:
        current = self._recovery_directory_tree_identity(root)
        if current != expected:
            raise StorageMigrationError(
                "A recovery folder was replaced, or a recovery directory was added, removed, or replaced during verification; activation is blocked"
            )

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
        source_resolved = source.resolve(strict=False)
        target_resolved = target.resolve(strict=False)
        if (
            source_resolved == target_resolved
            or self._is_within(source_resolved, target_resolved)
            or self._is_within(target_resolved, source_resolved)
        ):
            raise StorageMigrationError("Source and destination must be separate, non-overlapping paths")
        for other_field in self._FIELDS.values():
            if other_field == field:
                continue
            other_value = getattr(settings, other_field)
            if other_value is None:
                continue
            other = Path(other_value).expanduser().resolve(strict=False)
            # Compare resolved forms on both sides: on Windows the raw destination can
            # carry an 8.3 short name while the configured root resolves to the long
            # name, which made the overlap check miss and the settings validation fail
            # later with a different error.
            if (
                target_resolved == other
                or self._is_within(target_resolved, other)
                or self._is_within(other, target_resolved)
            ):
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
        verified_source_digests = {}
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
                # FlushFileBuffers needs a handle with write access: on Windows an
                # fsync on a read-only handle fails with EBADF and aborts the copy.
                with destination_file.open("rb+") as copied_file:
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
                verified_source_digests[relative.as_posix()] = source_digest
                copied += 1
                copied_bytes += original_size

            if copied != len(files) or copied_bytes != total_bytes:
                raise StorageMigrationError("Migration inventory did not match copied data")

            # A file can be created after the initial scan without changing any
            # already-copied file. Re-scan the complete source immediately before
            # publication so additions, removals, renames and late symlinks abort.
            final_files, final_total = self._scan(source)
            initial_inventory = {
                relative.as_posix(): (size, mtime)
                for _path, relative, size, mtime in files
            }
            final_inventory = {
                relative.as_posix(): (size, mtime)
                for _path, relative, size, mtime in final_files
            }
            if final_total != total_bytes or final_inventory != initial_inventory:
                raise StorageMigrationError(
                    "Source directory inventory changed during migration"
                )
            for source_file, relative, size, mtime in final_files:
                current = source_file.stat()
                if (
                    current.st_size != size
                    or current.st_mtime_ns != mtime
                    or self._digest(source_file)
                    != verified_source_digests.get(relative.as_posix())
                ):
                    raise StorageMigrationError(
                        "Source directory content changed before migration publication"
                    )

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
                recovery_id = None
                journal_error = None
                try:
                    recovery_id = self._write_recovery_record(storage_kind, source, target)
                except Exception as record_exc:
                    journal_error = record_exc
                detail = (
                    "Verified copy exists at " + str(target)
                    + ", but settings were not switched; the old location remains active "
                    "and the source folder was retained."
                )
                if recovery_id:
                    detail += " Recovery ID: " + recovery_id + "."
                else:
                    detail += " WARNING: the recovery journal could not be written; preserve both folders."
                error = StorageMigrationError(detail)
                if journal_error is not None:
                    raise error from journal_error
                raise error from exc

            manifest_id = None
            manifest_error = None
            try:
                manifest_id = self._write_completed_manifest(
                    storage_kind, source, target, files,
                    verified_source_digests, total_bytes,
                )
            except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
                # The destination is already active. Never misreport or roll back
                # a committed migration solely because its audit record failed.
                manifest_error = str(exc)
            return StorageMigrationResult(
                storage_kind=storage_kind, old_root=str(source), new_root=str(target),
                files_copied=copied, bytes_copied=copied_bytes, switched=True,
                source_retained=source.exists(), manifest_id=manifest_id,
                manifest_error=manifest_error,
            )
        except StorageMigrationError:
            raise
        except OSError as exc:
            raise StorageMigrationError("Storage migration failed before activation") from exc
        finally:
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)
