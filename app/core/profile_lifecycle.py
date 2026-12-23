"""Transactional removal of user-created assistant profiles.

The service archives every active conversation before deleting live snapshots,
keeps shared Persona records untouched, and removes the profile registry entry
only after the reversible preparation steps have succeeded. Runtime/task guards
are mandatory so callers cannot silently remove an assistant with live work.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import uuid
from pathlib import Path
from typing import Callable

from core.assistant_profiles import DEFAULTS, load_profiles, save_profiles
from core.profile_editor import _LOCK
from core.path_safety import (
    directory_chain_snapshot,
    directory_chain_unchanged,
    read_regular_file_no_follow,
)


_PROFILE_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
_BUILTIN_PROFILE_IDS = frozenset(profile.id for profile in DEFAULTS)


def _entry_exists(path: Path) -> bool:
    try:
        path.lstat()
        return True
    except FileNotFoundError:
        return False


def _entry_size(path: Path) -> int:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return 0
    return info.st_size if stat.S_ISREG(info.st_mode) else 0


def _safe_tree_size(path: Path) -> int:
    """Measure an owned backup tree without following links or special files."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return 0
    if stat.S_ISLNK(info.st_mode):
        raise ValueError("Avatar backup storage contains a symlink")
    if stat.S_ISREG(info.st_mode):
        return info.st_size
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("Avatar backup storage contains an unsupported filesystem entry")
    total = 0
    for child in path.iterdir():
        total += _safe_tree_size(child)
    return total


def _safe_avatar_backup_size(path: Path) -> int:
    """Validate the profile backup container and measure its contents safely."""
    if not _entry_exists(path):
        return 0
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise ValueError("Avatar backup profile entry must be a regular directory")
    return _safe_tree_size(path)


def _avatar_backup_path(avatar_store, profile_id: str) -> Path:
    """Resolve a profile backup directory while rejecting unsafe backup roots."""
    storage_root = Path(avatar_store.root)
    if _entry_exists(storage_root) and not stat.S_ISDIR(storage_root.lstat().st_mode):
        raise ValueError("Avatar model storage root is not a regular directory")
    backup_root = storage_root / ".backups"
    if _entry_exists(backup_root):
        info = backup_root.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Avatar backup root is not a regular directory")
    return backup_root / profile_id


def _remove_path(path: Path) -> None:
    """Remove an owned path without falling back to an unsafe recursive walker.

    CPython's shutil.rmtree selects its descriptor-relative implementation only
    when the platform advertises symlink-attack resistance. On platforms without
    that guarantee (notably common Windows builds), recursive cleanup is refused
    and the caller retains the recovery journal for manual review.
    """
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or stat.S_ISREG(info.st_mode):
        path.unlink()
        return
    if not stat.S_ISDIR(info.st_mode):
        raise OSError(errno.EPERM, "Refusing to remove a special filesystem entry", str(path))
    if not getattr(shutil.rmtree, "avoids_symlink_attacks", False):
        raise OSError(
            getattr(errno, "ENOTSUP", errno.EPERM),
            "Recursive cleanup is unavailable without descriptor-safe rmtree support",
            str(path),
        )
    shutil.rmtree(path)


class AssistantProfileLifecycle:
    """Inventory, archive and remove one custom profile with rollback guards."""

    def __init__(self, *, profiles_path, session_registry, session_store,
                 archive_store, avatar_store):
        self.profiles_path = Path(profiles_path).expanduser().absolute()
        self.session_registry = session_registry
        self.session_store = session_store
        self.archive_store = archive_store
        self.avatar_store = avatar_store
        if not callable(getattr(session_registry, "list_sessions", None)):
            raise ValueError("A live assistant session registry is required")
        if not callable(getattr(session_registry, "delete", None)) or not callable(
            getattr(session_registry, "restore_archived", None)
        ):
            raise ValueError("Session registry must support delete and archive restore")
        if not callable(getattr(session_store, "delete", None)) or not callable(
            getattr(session_store, "save", None)
        ):
            raise ValueError("A persistent session store is required")
        if not callable(getattr(archive_store, "archive", None)) or not callable(
            getattr(archive_store, "list_archives", None)
        ):
            raise ValueError("A verified conversation archive store is required")
        if not callable(getattr(avatar_store, "profile_dir", None)):
            raise ValueError("A per-assistant avatar store is required")

    def _profiles(self):
        return load_profiles(self.profiles_path)

    def _read_owned_snapshot(self, path: Path, profile_id: str):
        """Read a profile snapshot without following symlinks or accepting foreign data."""
        try:
            info = path.lstat()
        except FileNotFoundError:
            return ()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Profile snapshot is not a regular file")
        return self.session_store._read_snapshot(path, profile_id)

    def _journal_path(self, profile_id: str) -> Path:
        return self.profiles_path.parent / f".profile-removal-{profile_id}.json"

    def inventory(self, profile_id: str) -> dict:
        """Return measurable data ownership before any destructive operation."""
        if not isinstance(profile_id, str) or not _PROFILE_ID.fullmatch(profile_id):
            raise ValueError("Invalid assistant profile ID")
        profiles = self._profiles()
        profile = profiles.get(profile_id)
        if profile is None:
            raise KeyError("Assistant profile was not found")
        sessions = self.session_registry.list_sessions(profile_id=profile_id)
        archives = self.archive_store.list_archives(profile_id=profile_id)
        primary = self.session_store._path(profile_id)
        backup = self.session_store._backup_path(profile_id)
        legacy_backup = self.session_store._legacy_backup_path(profile_id)
        avatar_dir = self.avatar_store.profile_dir(profile_id)
        avatar_backup_dir = _avatar_backup_path(self.avatar_store, profile_id)
        avatar_backups_present = _entry_exists(avatar_backup_dir)
        avatar_backup_bytes = _safe_avatar_backup_size(avatar_backup_dir)
        return {
            "profile_id": profile_id,
            "display_name": profile.display_name,
            "built_in": profile_id in _BUILTIN_PROFILE_IDS,
            "persona_ref": profile.persona_ref or None,
            "active_conversation_count": len(sessions),
            "active_conversation_ids": [session.session_id for session in sessions],
            "archived_conversation_count": len(archives),
            "archived_conversation_ids": [item.session.session_id for item in archives],
            "archived_conversation_bytes": sum(_entry_size(item.path) for item in archives),
            "primary_snapshot_present": _entry_exists(primary),
            "primary_snapshot_bytes": _entry_size(primary),
            "recovery_backup_present": _entry_exists(backup),
            "recovery_backup_bytes": _entry_size(backup),
            "recovery_backup_path": str(backup) if _entry_exists(backup) else None,
            "legacy_recovery_backup_path": (
                str(legacy_backup) if legacy_backup != backup and _entry_exists(legacy_backup) else None
            ),
            "legacy_recovery_backup_present": (
                legacy_backup != backup and _entry_exists(legacy_backup)
            ),
            "legacy_recovery_backup_bytes": (
                _entry_size(legacy_backup) if legacy_backup != backup else 0
            ),
            "avatar_data_present": _entry_exists(avatar_dir),
            "avatar_backup_present": avatar_backups_present,
            "avatar_backup_path": str(avatar_backup_dir) if avatar_backups_present else None,
            "avatar_backup_bytes": avatar_backup_bytes,
            "avatar_data_bytes": sum(
                item.stat().st_size for item in avatar_dir.rglob("*")
                if item.is_file() and not item.is_symlink()
            ) if avatar_dir.is_dir() and not avatar_dir.is_symlink() else _entry_size(avatar_dir),
            "avatar_hud_enabled": self.avatar_store.hud_enabled(profile_id),
            "pending_removal": _entry_exists(self._journal_path(profile_id)),
        }

    @staticmethod
    def _write_journal(path: Path, record: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".profile-removal-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(record, stream, ensure_ascii=False, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def remove_custom_profile(self, profile_id: str, *, confirmed: bool,
                              active_profile_id: str,
                              runtime_quiescent: Callable[[str], bool],
                              tasks_disposed: Callable[[str], bool],
                              backups_disposed: Callable[[str, tuple[Path, ...]], bool]) -> dict:
        """Remove a custom profile only after archives and runtime/task guards pass.

        runtime_quiescent must confirm there are no open assistant windows,
        active response workers, or selected runtime bindings. tasks_disposed
        must confirm delegated work is stopped and any retained task history has
        been exported or otherwise explicitly retained by the caller.
        backups_disposed receives both conversation recovery snapshots and the
        profile's VRM backup directory. VRM backups are never moved into the
        active-avatar quarantine or deleted by this service; callers must retain,
        export, or explicitly disposition them before profile removal.
        """
        if not isinstance(profile_id, str) or not _PROFILE_ID.fullmatch(profile_id):
            raise ValueError("Invalid assistant profile ID")
        if confirmed is not True:
            raise PermissionError("Assistant profile removal requires explicit confirmation")
        if (not callable(runtime_quiescent) or not callable(tasks_disposed)
                or not callable(backups_disposed)):
            raise ValueError("Runtime, task-history and recovery-backup disposition guards are required")
        if not isinstance(active_profile_id, str) or not _PROFILE_ID.fullmatch(active_profile_id):
            raise ValueError("The active assistant identity must be supplied")
        if profile_id == active_profile_id:
            raise ValueError("The active assistant cannot be removed; switch assistants first")

        with _LOCK:
            profiles = self._profiles()
            profile = profiles.get(profile_id)
            if profile is None:
                raise KeyError("Assistant profile was not found")
            if profile_id in _BUILTIN_PROFILE_IDS:
                raise PermissionError("Built-in assistant profiles cannot be removed")
            journal = self._journal_path(profile_id)
            if _entry_exists(journal):
                raise RuntimeError("A previous profile-removal operation needs recovery review")
            if runtime_quiescent(profile_id) is not True:
                raise RuntimeError("Assistant windows or response workers are still active")
            if tasks_disposed(profile_id) is not True:
                raise RuntimeError("Delegated tasks are active or task history has no approved disposition")
            avatar_backup_dir = _avatar_backup_path(self.avatar_store, profile_id)
            if _entry_exists(avatar_backup_dir):
                # Fail closed for symlinks, non-directory profile entries and
                # unsafe descendants. VRM archives are not conversation snapshots.
                _safe_avatar_backup_size(avatar_backup_dir)
            conversation_backup_paths = tuple(dict.fromkeys(
                path for path in (
                    self.session_store._backup_path(profile_id),
                    self.session_store._legacy_backup_path(profile_id),
                )
                if _entry_exists(path)
            ))
            backup_paths = tuple(dict.fromkeys(
                conversation_backup_paths
                + ((avatar_backup_dir,) if _entry_exists(avatar_backup_dir) else ())
            ))
            if backup_paths and backups_disposed(profile_id, backup_paths) is not True:
                raise RuntimeError(
                    "Recovery backups were not exported, retained elsewhere, or explicitly approved for deletion"
                )

            live_sessions = tuple(
                self.session_registry.list_sessions(profile_id=profile_id)
            )
            sessions_by_id = {session.session_id: session for session in live_sessions}
            primary_path = self.session_store._path(profile_id)
            for stored_session in self._read_owned_snapshot(primary_path, profile_id):
                current = sessions_by_id.get(stored_session.session_id)
                if current is not None and current != stored_session:
                    raise RuntimeError(
                        "The live registry and primary snapshot disagree; resolve the conflict before removal"
                    )
                sessions_by_id.setdefault(stored_session.session_id, stored_session)

            # A recovery snapshot can contain older or additional conversations
            # that are absent from the active registry. Archive those too. If a
            # backup contains a different version of an already-known session,
            # the mandatory backup disposition callback has already required the
            # user to export/retain it or explicitly approve its deletion.
            for backup_path in conversation_backup_paths:
                for stored_session in self._read_owned_snapshot(backup_path, profile_id):
                    sessions_by_id.setdefault(stored_session.session_id, stored_session)
            sessions = tuple(sessions_by_id.values())

            archived = []
            for session in sessions:
                item = self.archive_store.archive(
                    session, assistant_name=profile.display_name
                )
                if item.session != session or item.session.profile_id != profile_id:
                    raise RuntimeError("Conversation archive verification failed")
                archived.append(item)

            # Re-open all copies before the first live session is removed.
            verified = {
                item.session.session_id: item.session
                for item in self.archive_store.list_archives(profile_id=profile_id)
            }
            for session in sessions:
                if verified.get(session.session_id) != session:
                    raise RuntimeError("A profile-owned conversation has no verified archive copy")

            avatar_dir = self.avatar_store.profile_dir(profile_id)
            avatar_existed = _entry_exists(avatar_dir)
            hud_was_enabled = self.avatar_store.hud_enabled(profile_id)
            quarantine = None
            if avatar_existed:
                quarantine = self.avatar_store.root / (
                    f".profile-removal-{profile_id}-{uuid.uuid4().hex}.pending"
                )
                if _entry_exists(quarantine):
                    raise FileExistsError("Avatar quarantine destination already exists")

            record = {
                "schema_version": 1,
                "profile_id": profile_id,
                "display_name": profile.display_name,
                "state": "prepared",
                "archived_session_ids": [session.session_id for session in sessions],
                "avatar_quarantine": str(quarantine) if quarantine else None,
                "avatar_hud_was_enabled": hud_was_enabled,
            }
            self._write_journal(journal, record)
            removed_sessions = []
            registry_committed = False
            try:
                for session in live_sessions:
                    if not self.session_registry.delete(
                        session.session_id, profile_id=profile_id
                    ):
                        raise RuntimeError("A conversation changed during profile removal")
                    removed_sessions.append(session)

                # The store tombstone prevents a surviving recovery snapshot from
                # resurrecting transcripts after the live registry is cleared.
                self.session_store.delete(profile_id)
                record["state"] = "sessions_archived_and_tombstoned"
                self._write_journal(journal, record)

                if avatar_existed:
                    os.replace(avatar_dir, quarantine)
                self.avatar_store.set_hud_enabled(profile_id, False)
                record["state"] = "profile_data_staged"
                self._write_journal(journal, record)

                profiles.pop(profile_id)
                save_profiles(self.profiles_path, profiles)
                registry_committed = True
                record["state"] = "registry_removed_cleanup_pending"
                self._write_journal(journal, record)
            except Exception:
                if not registry_committed:
                    restore_errors = []
                    for session in removed_sessions:
                        try:
                            self.session_registry.restore_archived(session)
                        except Exception as exc:
                            restore_errors.append(type(exc).__name__)
                    try:
                        current = self.session_registry.list_sessions(profile_id=profile_id)
                        self.session_store.save(profile_id, current)
                    except Exception as exc:
                        restore_errors.append(type(exc).__name__)
                    try:
                        if quarantine is not None and _entry_exists(quarantine):
                            os.replace(quarantine, avatar_dir)
                        self.avatar_store.set_hud_enabled(profile_id, hud_was_enabled)
                    except Exception as exc:
                        restore_errors.append(type(exc).__name__)
                    if restore_errors:
                        record["state"] = "rollback_incomplete"
                        record["rollback_errors"] = restore_errors
                        self._write_journal(journal, record)
                        raise RuntimeError(
                            "Profile removal failed and rollback is incomplete; "
                            f"recovery journal retained at {journal}"
                        )
                    journal.unlink(missing_ok=True)
                raise

            try:
                if quarantine is not None:
                    _remove_path(quarantine)
                journal.unlink(missing_ok=True)
                return {
                    "profile_id": profile_id,
                    "removed": True,
                    "archived_conversation_count": len(archived),
                    "avatar_removed": avatar_existed,
                    "shared_persona_preserved": bool(profile.persona_ref),
                    "cleanup_pending": False,
                }
            except OSError as exc:
                record["state"] = "registry_removed_cleanup_pending"
                record["cleanup_error"] = type(exc).__name__
                self._write_journal(journal, record)
                return {
                    "profile_id": profile_id,
                    "removed": True,
                    "archived_conversation_count": len(archived),
                    "avatar_removed": False,
                    "shared_persona_preserved": bool(profile.persona_ref),
                    "cleanup_pending": True,
                    "recovery_journal": str(journal),
                }

    def recover_pending_cleanup(
        self, profile_id: str, *, expected_journal_fingerprint: str | None = None
    ) -> bool:
        """Finish committed cleanup, optionally bound to a freshly reviewed journal.

        The optional fingerprint prevents a confirmed UI action from applying to
        a different valid journal that replaced the row after the review scan.
        """
        if expected_journal_fingerprint is not None and (
            not isinstance(expected_journal_fingerprint, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected_journal_fingerprint)
        ):
            raise ValueError("Invalid expected recovery journal fingerprint")
        if not isinstance(profile_id, str) or not _PROFILE_ID.fullmatch(profile_id):
            raise ValueError("Invalid assistant profile ID")
        with _LOCK:
            journal = self._journal_path(profile_id)
            if not _entry_exists(journal):
                return False
            try:
                initial_journal_info = journal.lstat()
            except OSError as exc:
                raise RuntimeError("Profile-removal recovery journal is unreadable") from exc
            if not stat.S_ISREG(initial_journal_info.st_mode):
                raise ValueError("Profile-removal recovery journal must be a regular file")
            try:
                journal_bytes = read_regular_file_no_follow(journal, max_bytes=1024 * 1024)
                record = json.loads(journal_bytes.decode("utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise RuntimeError("Profile-removal recovery journal is unreadable") from exc
            journal_chain = directory_chain_snapshot(journal.parent)
            try:
                journal_info = journal.lstat()
            except OSError as exc:
                raise RuntimeError("Profile-removal recovery journal changed after read") from exc
            if (
                journal_chain is None
                or not directory_chain_unchanged(journal.parent, journal_chain)
                or not stat.S_ISREG(journal_info.st_mode)
            ):
                raise RuntimeError("Profile-removal recovery journal path is unsafe")
            if (
                not isinstance(record, dict)
                or type(record.get("schema_version")) is not int
                or record.get("schema_version") != 1
                or record.get("profile_id") != profile_id
            ):
                raise ValueError("Profile-removal recovery journal identity is invalid")
            if expected_journal_fingerprint is not None:
                actual_fingerprint = hashlib.sha256(
                    json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                if actual_fingerprint != expected_journal_fingerprint:
                    raise RuntimeError(
                        "Profile-removal recovery journal changed after the review confirmation"
                    )
            if record.get("state") != "registry_removed_cleanup_pending":
                raise RuntimeError(
                    "Recovery journal is not committed for cleanup; preserve it for rollback review"
                )
            if profile_id in self._profiles():
                raise RuntimeError(
                    "Profile still exists; pending operation requires rollback review, not cleanup"
                )
            quarantine_value = record.get("avatar_quarantine")
            if quarantine_value is not None:
                if not isinstance(quarantine_value, str) or not quarantine_value:
                    raise ValueError("Avatar cleanup path is invalid")
                quarantine = Path(quarantine_value).absolute()
                root = Path(self.avatar_store.root).expanduser().absolute()
                expected_prefix = f".profile-removal-{profile_id}-"
                root_chain = directory_chain_snapshot(root)
                if (
                    root_chain is None
                    or not directory_chain_unchanged(root, root_chain)
                    or os.path.normcase(str(quarantine.parent)) != os.path.normcase(str(root))
                    or not re.fullmatch(
                        re.escape(expected_prefix) + r"[a-f0-9]{32}\.pending",
                        quarantine.name,
                    )
                ):
                    raise ValueError("Avatar cleanup path is outside its owned quarantine")
                quarantine_info = None
                if _entry_exists(quarantine):
                    quarantine_info = quarantine.lstat()
                    if not (
                        stat.S_ISDIR(quarantine_info.st_mode)
                        or stat.S_ISLNK(quarantine_info.st_mode)
                    ):
                        raise ValueError("Avatar cleanup quarantine has an unsupported file type")
                if not directory_chain_unchanged(root, root_chain):
                    raise RuntimeError("Avatar cleanup root changed during recovery")
                if quarantine_info is not None:
                    latest_quarantine_info = quarantine.lstat()
                    if (
                        latest_quarantine_info.st_dev != quarantine_info.st_dev
                        or latest_quarantine_info.st_ino != quarantine_info.st_ino
                        or not directory_chain_unchanged(root, root_chain)
                    ):
                        raise RuntimeError("Avatar quarantine changed before cleanup")
                    _remove_path(quarantine)
                    if not directory_chain_unchanged(root, root_chain):
                        raise RuntimeError("Avatar cleanup root changed during deletion")
            latest_journal_info = journal.lstat()
            if (
                not directory_chain_unchanged(journal.parent, journal_chain)
                or not stat.S_ISREG(latest_journal_info.st_mode)
                or latest_journal_info.st_dev != journal_info.st_dev
                or latest_journal_info.st_ino != journal_info.st_ino
            ):
                raise RuntimeError("Profile-removal recovery journal changed before removal")
            journal.unlink()
            return True
