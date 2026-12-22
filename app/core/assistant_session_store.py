"""Explicit, versioned local persistence for interactive assistant sessions.

This adapter is opt-in: the caller chooses the directory and when to save or
restore. Files contain plaintext conversation text; permission hardening is
not encryption and the directory must be private to the OS user.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path
from typing import Iterable

from core.assistant_sessions import (
    AssistantSession,
    SessionMessage,
    _ALLOWED_ROLES,
    _MAX_MESSAGE_CHARS,
    _MAX_PROFILE_ID,
    _MAX_SESSION_TITLE,
)

_SCHEMA_VERSION = 1
_MAX_SESSIONS = 256
_MAX_MESSAGES = 2000
_MAX_FILE_BYTES = 16 * 1024 * 1024


class AssistantSessionStore:
    """Save and restore one profile's sessions in a caller-selected directory."""

    def __init__(
        self,
        directory: str | os.PathLike[str],
        *,
        quota_manager=None,
        backup_directory: str | os.PathLike[str] | None = None,
        backup_quota_manager=None,
    ) -> None:
        if directory is None:
            raise ValueError("A caller-selected storage directory is required")
        self._directory = Path(directory).expanduser().absolute()
        self._backup_directory = (
            Path(backup_directory).expanduser().absolute()
            if backup_directory is not None else self._directory
        )
        self._quota_manager = quota_manager
        self._backup_quota_manager = backup_quota_manager
        if quota_manager is not None:
            reserve = getattr(quota_manager, "reserve", None)
            root = getattr(quota_manager, "root", None)
            if not callable(reserve) or root is None:
                raise ValueError("quota_manager must provide root and reserve")
            library_root = Path(root).expanduser().resolve()
            storage_directory = self._directory.resolve()
            if storage_directory != library_root and library_root not in storage_directory.parents:
                raise ValueError("Session storage must be inside the quota-managed library")
        if (
            self._backup_directory.resolve() != self._directory.resolve()
            and quota_manager is not None
            and backup_quota_manager is None
        ):
            raise ValueError("A separate backup directory requires its own quota manager")
        if backup_quota_manager is not None:
            reserve_backup = getattr(backup_quota_manager, "reserve", None)
            backup_root = getattr(backup_quota_manager, "root", None)
            if not callable(reserve_backup) or backup_root is None:
                raise ValueError("backup_quota_manager must provide root and reserve")
            if Path(backup_root).expanduser().resolve() != self._backup_directory.resolve():
                raise ValueError("Backup quota root must match the backup directory")
        self._recovered_profiles: set[str] = set()

    @staticmethod
    def _profile(value: str) -> str:
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value.strip()) > _MAX_PROFILE_ID
        ):
            raise ValueError("Invalid assistant profile ID")
        return value.strip()

    def _path(self, profile_id: str) -> Path:
        digest = hashlib.sha256(profile_id.encode("utf-8")).hexdigest()
        return self._directory / ("assistant-sessions-" + digest + ".json")

    @staticmethod
    def _time(value, field: str, optional: bool = False):
        if optional and value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Invalid " + field)
        try:
            value = float(value)
        except (OverflowError, ValueError) as exc:
            raise ValueError("Invalid " + field) from exc
        if not math.isfinite(value) or value < 0:
            raise ValueError("Invalid " + field)
        return value

    @staticmethod
    def _valid_role(value) -> bool:
        return isinstance(value, str) and value in _ALLOWED_ROLES

    @classmethod
    def _encode(cls, session: AssistantSession, profile_id: str) -> dict:
        if not isinstance(session, AssistantSession) or session.profile_id != profile_id:
            raise ValueError("Every session must belong to the selected assistant")
        if (
            not isinstance(session.session_id, str)
            or not session.session_id.strip()
            or session.session_id != session.session_id.strip()
            or len(session.session_id) > 64
        ):
            raise ValueError("Invalid session ID")
        if (
            not isinstance(session.title, str)
            or not session.title.strip()
            or len(session.title) > _MAX_SESSION_TITLE
        ):
            raise ValueError("Invalid session title")
        if (
            type(session.pinned) is not bool
            or not isinstance(session.messages, (tuple, list))
            or len(session.messages) > _MAX_MESSAGES
        ):
            raise ValueError("Invalid session metadata or message count")

        messages = []
        for msg in session.messages:
            if (
                not isinstance(msg, SessionMessage)
                or not cls._valid_role(msg.role)
                or not isinstance(msg.content, str)
                or not msg.content.strip()
                or len(msg.content) > _MAX_MESSAGE_CHARS
            ):
                raise ValueError("Invalid session message")
            messages.append(
                {
                    "role": msg.role,
                    "content": msg.content,
                    "created_at": cls._time(msg.created_at, "message timestamp"),
                }
            )

        return {
            "session_id": session.session_id,
            "profile_id": profile_id,
            "title": session.title,
            "created_at": cls._time(session.created_at, "created_at"),
            "updated_at": cls._time(session.updated_at, "updated_at"),
            "closed_at": cls._time(session.closed_at, "closed_at", True),
            "pinned": session.pinned,
            "messages": messages,
        }

    @staticmethod
    def _existing_size(path: Path) -> int:
        try:
            return path.stat().st_size
        except FileNotFoundError:
            return 0

    def _backup_path(self, profile_id: str) -> Path:
        digest = hashlib.sha256(profile_id.encode("utf-8")).hexdigest()
        return self._backup_directory / ("assistant-sessions-" + digest + ".json.bak")

    def _legacy_backup_path(self, profile_id: str) -> Path:
        """Return the old same-folder backup path used before separate roots."""
        digest = hashlib.sha256(profile_id.encode("utf-8")).hexdigest()
        return self._directory / ("assistant-sessions-" + digest + ".json.bak")

    def _deleted_path(self, profile_id: str) -> Path:
        """Durable tombstone preventing recovery of intentionally deleted data."""
        return self._path(profile_id).with_suffix(".json.deleted")

    def _clearing_path(self, profile_id: str) -> Path:
        """Durable marker hiding snapshots while a clear operation commits."""
        return self._path(profile_id).with_suffix(".json.clearing")

    @staticmethod
    def _path_exists(path: Path) -> bool:
        """Check the directory entry itself, including dangling symlinks."""
        try:
            path.lstat()
            return True
        except FileNotFoundError:
            return False

    @property
    def recovered_profiles(self) -> tuple[str, ...]:
        """Profiles whose last readable snapshot came from a recovery backup."""
        return tuple(sorted(self._recovered_profiles))

    def _atomic_write(self, destination: Path, payload: bytes) -> None:
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=".sessions-",
                suffix=".tmp",
                dir=destination.parent,
                delete=False,
            ) as handle:
                temp_name = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(temp_name, 0o600)
            except OSError:
                pass
            os.replace(temp_name, destination)
            temp_name = None
            # Persist the directory entry update where the platform supports it.
            if os.name != "nt":
                directory_fd = None
                try:
                    directory_fd = os.open(destination.parent, os.O_RDONLY)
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

    def migrate_legacy_backups(self) -> tuple[int, int]:
        """Copy legacy same-folder backups into the selected backup root.

        Source copies are deliberately retained. Repeated startup calls are
        idempotent: identical destinations are accepted, conflicting copies
        are never overwritten, and deletion/clear markers suppress stale copies.
        Returns (copied, skipped_corrupt_or_deleted).
        """
        if self._backup_directory.resolve() == self._directory.resolve():
            return (0, 0)
        if self._quota_manager is not None:
            self._quota_manager.snapshot()
        if self._backup_quota_manager is not None:
            self._backup_quota_manager.snapshot()
        self._backup_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        copied = 0
        skipped = 0
        for source in sorted(self._directory.glob("assistant-sessions-*.json.bak")):
            if source.is_symlink() or not source.is_file():
                skipped += 1
                continue
            try:
                payload = source.read_bytes()
                if len(payload) > _MAX_FILE_BYTES:
                    skipped += 1
                    continue
                raw = json.loads(payload.decode("utf-8"))
                profile_id = self._profile(raw.get("profile_id")) if isinstance(raw, dict) else ""
                if source != self._path(profile_id).with_suffix(".json.bak"):
                    skipped += 1
                    continue
                if self._path_exists(self._deleted_path(profile_id)):
                    # A durable deletion tombstone is the user's explicit
                    # instruction to remove stale same-folder copies left by
                    # an interrupted pre-migration deletion.
                    self._path(profile_id).unlink(missing_ok=True)
                    source.unlink(missing_ok=True)
                    external_backup = self._backup_path(profile_id)
                    if external_backup != source and self._backup_quota_manager is not None:
                        try:
                            self._backup_quota_manager.snapshot()
                        except (OSError, ValueError, RuntimeError):
                            skipped += 1
                            continue
                        external_backup.unlink(missing_ok=True)
                    skipped += 1
                    continue
                if self._path_exists(self._clearing_path(profile_id)):
                    # An interrupted clear remains fail-closed. Preserve its
                    # old backup until a later explicit save commits new data.
                    skipped += 1
                    continue
                self._decode_snapshot(profile_id, raw)
                destination = self._backup_path(profile_id)
                if destination.is_symlink():
                    raise ValueError("Legacy backup destination cannot be a symbolic link")
                if destination.exists():
                    existing = destination.read_bytes()
                    if existing == payload:
                        continue
                    try:
                        existing_raw = json.loads(existing.decode("utf-8"))
                        self._decode_snapshot(profile_id, existing_raw)
                    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
                        raise FileExistsError(
                            "An invalid recovery backup already occupies the destination; "
                            "the legacy copy was retained"
                        ) from exc
                    # A different but valid backup may be newer than the legacy
                    # copy. Never replace either copy automatically.
                    continue
                reservation = (
                    self._backup_quota_manager.reserve(len(payload))
                    if self._backup_quota_manager is not None else None
                )
                if reservation is None:
                    published = self._atomic_write_new(destination, payload)
                else:
                    with reservation:
                        published = self._atomic_write_new(destination, payload)
                if not published:
                    existing = destination.read_bytes()
                    try:
                        self._decode_snapshot(
                            profile_id, json.loads(existing.decode("utf-8"))
                        )
                    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
                        raise FileExistsError(
                            "A conflicting invalid recovery backup occupies the destination"
                        ) from exc
                    continue
                verified = destination.read_bytes()
                if (
                    hashlib.sha256(verified).digest() != hashlib.sha256(payload).digest()
                    or self._decode_snapshot(profile_id, json.loads(verified.decode("utf-8")))
                    != self._decode_snapshot(profile_id, raw)
                ):
                    destination.unlink(missing_ok=True)
                    raise ValueError("Legacy recovery backup verification failed")
                copied += 1
            except FileExistsError:
                # A conflicting archive for one profile must not prevent
                # unrelated valid profiles from being migrated on this run.
                skipped += 1
                continue
            except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
                skipped += 1
        return (copied, skipped)

    @staticmethod
    def _atomic_write_new(destination: Path, payload: bytes) -> bool:
        """Publish a new file atomically without replacing a concurrent entry."""
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".sessions-new-", suffix=".tmp",
                dir=destination.parent, delete=False,
            ) as handle:
                temp_name = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(temp_name, 0o600)
            except OSError:
                pass
            try:
                os.link(temp_name, destination)
            except FileExistsError:
                return False
            if os.name != "nt":
                descriptor = None
                try:
                    descriptor = os.open(destination.parent, os.O_RDONLY)
                    os.fsync(descriptor)
                except OSError:
                    pass
                finally:
                    if descriptor is not None:
                        os.close(descriptor)
            return True
        finally:
            if temp_name is not None:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass

    def _decode_snapshot(self, profile_id: str, raw: object) -> tuple[AssistantSession, ...]:
        schema_version = raw.get("schema_version") if isinstance(raw, dict) else None
        if (
            not isinstance(raw, dict)
            or type(schema_version) is not int
            or schema_version != _SCHEMA_VERSION
            or raw.get("profile_id") != profile_id
            or not isinstance(raw.get("sessions"), list)
            or len(raw["sessions"]) > _MAX_SESSIONS
        ):
            raise ValueError("Unsupported or invalid session snapshot")

        result, seen = [], set()
        for row in raw["sessions"]:
            if not isinstance(row, dict) or row.get("profile_id") != profile_id:
                raise ValueError("Session owner mismatch")

            sid = row.get("session_id")
            title = row.get("title")
            pinned = row.get("pinned")
            messages_raw = row.get("messages")
            if (
                not isinstance(sid, str)
                or not sid.strip()
                or sid != sid.strip()
                or len(sid) > 64
                or sid in seen
                or not isinstance(title, str)
                or not title.strip()
                or len(title) > _MAX_SESSION_TITLE
                or type(pinned) is not bool
                or not isinstance(messages_raw, list)
                or len(messages_raw) > _MAX_MESSAGES
            ):
                raise ValueError("Invalid session record")
            seen.add(sid)

            messages = []
            for msg in messages_raw:
                if not isinstance(msg, dict):
                    raise ValueError("Invalid message record")
                role, content = msg.get("role"), msg.get("content")
                if (
                    not self._valid_role(role)
                    or not isinstance(content, str)
                    or not content.strip()
                    or len(content) > _MAX_MESSAGE_CHARS
                ):
                    raise ValueError("Invalid message content")
                messages.append(
                    SessionMessage(
                        role,
                        content,
                        self._time(msg.get("created_at"), "message timestamp"),
                    )
                )

            result.append(
                AssistantSession(
                    sid,
                    profile_id,
                    title,
                    self._time(row.get("created_at"), "created_at"),
                    self._time(row.get("updated_at"), "updated_at"),
                    self._time(row.get("closed_at"), "closed_at", True),
                    tuple(messages),
                    pinned,
                )
            )
        return tuple(sorted(result, key=lambda item: (not item.pinned, -item.updated_at)))

    def _read_snapshot(self, source: Path, profile_id: str) -> tuple[AssistantSession, ...]:
        if source.stat().st_size > _MAX_FILE_BYTES:
            raise ValueError("Session snapshot exceeds size limit")
        raw = json.loads(source.read_text(encoding="utf-8"))
        return self._decode_snapshot(profile_id, raw)

    def save(
        self, profile_id: str, sessions: Iterable[AssistantSession], *, preserve_backup: bool = True
    ) -> Path:
        profile_id = self._profile(profile_id)
        rows = list(sessions)
        if len(rows) > _MAX_SESSIONS:
            raise ValueError("Too many sessions")
        encoded = [self._encode(item, profile_id) for item in rows]
        ids = [item["session_id"] for item in encoded]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate session IDs")

        payload = json.dumps(
            {
                "schema_version": _SCHEMA_VERSION,
                "profile_id": profile_id,
                "sessions": encoded,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        if len(payload) > _MAX_FILE_BYTES:
            raise ValueError("Session snapshot exceeds size limit")

        if self._quota_manager is not None:
            self._quota_manager.snapshot()
        if self._backup_quota_manager is not None:
            self._backup_quota_manager.snapshot()
        self._directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._backup_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        for storage_directory in {self._directory, self._backup_directory}:
            try:
                os.chmod(storage_directory, 0o700)
            except OSError:
                pass

        destination = self._path(profile_id)
        backup = self._backup_path(profile_id)
        deleted_marker = self._deleted_path(profile_id)
        clearing_marker = self._clearing_path(profile_id)
        if self._path_exists(deleted_marker):
            # A prior profile deletion may have been interrupted after its
            # tombstone was committed. Remove every old copy, including the
            # pre-P208.5 same-folder backup, before allowing reactivation.
            destination.unlink(missing_ok=True)
            backup.unlink(missing_ok=True)
            legacy_backup = self._legacy_backup_path(profile_id)
            if legacy_backup != backup:
                legacy_backup.unlink(missing_ok=True)
            clearing_marker.unlink(missing_ok=True)
            deleted_marker.unlink()
        if not preserve_backup or self._path_exists(clearing_marker):
            # Capture the previous backup before placing the privacy barrier.
            try:
                previous_backup = backup.read_bytes()
            except FileNotFoundError:
                previous_backup = None
            # Hide all snapshots while a privacy-sensitive dual-file commit is
            # in progress. A crash cannot expose the older primary or backup.
            self._atomic_write(
                clearing_marker,
                json.dumps({"schema_version": _SCHEMA_VERSION, "profile_id": profile_id},
                           separators=(",", ":")).encode("utf-8"),
            )
            primary_committed = False
            try:
                if self._backup_directory == self._directory:
                    reservations = [
                        self._quota_manager.reserve(
                            max(0, len(payload) * 2
                                - self._existing_size(backup)
                                - self._existing_size(destination))
                        )
                    ] if self._quota_manager is not None else []
                else:
                    reservations = []
                    if self._backup_quota_manager is not None:
                        reservations.append(
                            self._backup_quota_manager.reserve(
                                max(0, len(payload) - self._existing_size(backup))
                            )
                        )
                    if self._quota_manager is not None:
                        reservations.append(
                            self._quota_manager.reserve(
                                max(0, len(payload) - self._existing_size(destination))
                            )
                        )
                with ExitStack() as stack:
                    for reservation in reservations:
                        stack.enter_context(reservation)
                    self._atomic_write(backup, payload)
                    self._atomic_write(destination, payload)
                primary_committed = True
                legacy_backup = self._legacy_backup_path(profile_id)
                if legacy_backup != backup:
                    # Keep the privacy barrier until obsolete plaintext has
                    # been removed from the legacy location as well.
                    legacy_backup.unlink(missing_ok=True)
                clearing_marker.unlink()
            except Exception:
                # Before primary commit, restore the previous backup and then
                # remove the barrier. If rollback fails, keep it. After primary
                # commit, keep the barrier until a later save completes cleanup.
                if not primary_committed:
                    rollback_ok = False
                    try:
                        if previous_backup is None:
                            backup.unlink(missing_ok=True)
                        else:
                            self._atomic_write(backup, previous_backup)
                        rollback_ok = True
                    except OSError:
                        rollback_ok = False
                    if rollback_ok:
                        try:
                            clearing_marker.unlink(missing_ok=True)
                        except OSError:
                            pass
                raise
            self._recovered_profiles.discard(profile_id)
            return destination
        if preserve_backup:
            # Rotate only a validated primary snapshot; never replace a known-good
            # backup with corrupt bytes.
            try:
                self._read_snapshot(destination, profile_id)
                previous_bytes = destination.read_bytes()
            except FileNotFoundError:
                previous_bytes = None
            except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
                previous_bytes = None
            reserve_bytes = len(payload) + (
                len(previous_bytes) if previous_bytes is not None else 0
            ) - self._existing_size(destination)
            if previous_bytes is not None:
                reserve_bytes -= self._existing_size(backup)
            reserve_bytes = max(0, reserve_bytes)
            if self._backup_directory == self._directory:
                reservations = [
                    self._quota_manager.reserve(reserve_bytes)
                ] if self._quota_manager is not None else []
            else:
                reservations = []
                if previous_bytes is not None and self._backup_quota_manager is not None:
                    reservations.append(
                        self._backup_quota_manager.reserve(
                            max(0, len(previous_bytes) - self._existing_size(backup))
                        )
                    )
                if self._quota_manager is not None:
                    reservations.append(
                        self._quota_manager.reserve(
                            max(0, len(payload) - self._existing_size(destination))
                        )
                    )
            with ExitStack() as stack:
                for reservation in reservations:
                    stack.enter_context(reservation)
                if previous_bytes is not None:
                    self._atomic_write(backup, previous_bytes)
                self._atomic_write(destination, payload)
        self._recovered_profiles.discard(profile_id)
        return destination

    def load(self, profile_id: str) -> tuple[AssistantSession, ...]:
        profile_id = self._profile(profile_id)
        source = self._path(profile_id)
        backup = self._backup_path(profile_id)
        # The marker is authoritative even if a crash or filesystem error left
        # one of the old snapshots behind. Never resurrect deleted transcripts.
        if self._path_exists(self._deleted_path(profile_id)) or self._path_exists(self._clearing_path(profile_id)):
            self._recovered_profiles.discard(profile_id)
            return ()
        if self._quota_manager is not None:
            self._quota_manager.snapshot()
        if self._backup_quota_manager is not None:
            self._backup_quota_manager.snapshot()
        try:
            return self._read_snapshot(source, profile_id)
        except FileNotFoundError:
            try:
                restored = self._read_snapshot(backup, profile_id)
            except FileNotFoundError:
                return ()
            except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as backup_error:
                raise ValueError("Primary and backup session snapshots are unavailable or corrupt") from backup_error
            self._recovered_profiles.add(profile_id)
            return restored
        except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as primary_error:
            try:
                restored = self._read_snapshot(backup, profile_id)
            except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as backup_error:
                raise ValueError("Primary and backup session snapshots are corrupt or unreadable") from primary_error
            self._recovered_profiles.add(profile_id)
            return restored

    def delete(self, profile_id: str) -> bool:
        """Delete both snapshots behind a durable no-resurrection tombstone.

        The marker is committed before either snapshot is removed. If a later
        unlink fails or the process stops midway, load() still treats the
        profile as deleted and cannot fall back to a surviving backup.
        """
        profile_id = self._profile(profile_id)
        primary = self._path(profile_id)
        backup = self._backup_path(profile_id)
        legacy_backup = self._legacy_backup_path(profile_id)
        marker = self._deleted_path(profile_id)
        clearing_marker = self._clearing_path(profile_id)
        deleted = (self._path_exists(primary) or self._path_exists(backup)
                   or self._path_exists(clearing_marker))
        if not deleted and not self._path_exists(marker):
            self._recovered_profiles.discard(profile_id)
            return False
        if self._quota_manager is not None:
            self._quota_manager.snapshot()
        if self._backup_quota_manager is not None:
            self._backup_quota_manager.snapshot()
        self._directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        tombstone = json.dumps(
            {"schema_version": _SCHEMA_VERSION, "profile_id": profile_id},
            separators=(",", ":"),
        ).encode("utf-8")
        self._atomic_write(marker, tombstone)
        # The marker is now authoritative, even if a later unlink fails.
        self._recovered_profiles.discard(profile_id)
        # Keep the marker until a future explicit save removes stale copies
        # and reactivates the profile. If unlink fails, the marker remains.
        primary.unlink(missing_ok=True)
        backup.unlink(missing_ok=True)
        if legacy_backup != backup:
            legacy_backup.unlink(missing_ok=True)
        # Deletion supersedes any interrupted clear transaction. The deletion
        # tombstone remains authoritative if removing this secondary marker fails.
        clearing_marker.unlink(missing_ok=True)
        return deleted
