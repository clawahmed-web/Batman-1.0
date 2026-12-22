"""Verified per-conversation archive storage, separate from live sessions."""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSession


_SCHEMA_VERSION = 1
_MAX_ARCHIVE_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True)
class ArchivedConversation:
    session: AssistantSession
    archived_at: float
    path: Path
    assistant_name: str | None = None


class ConversationArchiveStore:
    """Store independently verifiable conversation copies in a user archive root.

    The archive is intentionally not a backup of the live profile snapshot and
    is not assistant persistent memory. Archiving never removes the live record.
    """

    def __init__(self, directory: str | os.PathLike[str], *, quota_manager=None) -> None:
        if directory is None:
            raise ValueError("An archive directory is required")
        self._directory = Path(directory).expanduser()
        self._validator = AssistantSessionStore(self._directory)
        self._quota_manager = quota_manager
        if quota_manager is not None:
            if not callable(getattr(quota_manager, "reserve", None)):
                raise ValueError("quota_manager must provide reserve")
            if Path(quota_manager.root).resolve() != self._directory.resolve():
                raise ValueError("Archive quota root must match the archive directory")

    @staticmethod
    def _profile_folder(profile_id: str) -> str:
        if (
            not isinstance(profile_id, str)
            or not profile_id.strip()
            or profile_id != profile_id.strip()
            or len(profile_id) > 48
        ):
            raise ValueError("Invalid assistant profile ID")
        return hashlib.sha256(profile_id.encode("utf-8")).hexdigest()

    def _path(self, profile_id: str, session_id: str) -> Path:
        if (
            not isinstance(session_id, str)
            or not session_id.strip()
            or session_id != session_id.strip()
            or len(session_id) > 64
            or any(not (char.isalnum() or char in "-_") for char in session_id)
        ):
            raise ValueError("Invalid conversation ID")
        return self._directory / self._profile_folder(profile_id) / (session_id + ".json")

    def _decode(self, path: Path) -> ArchivedConversation:
        try:
            info = path.lstat()
        except OSError as exc:
            raise ValueError("Archive item cannot be inspected") from exc
        if path.is_symlink() or not path.is_file() or info.st_size > _MAX_ARCHIVE_BYTES:
            raise ValueError("Archive item is unsafe or too large")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise ValueError("Archive item is corrupt or unreadable") from exc
        if (
            not isinstance(raw, dict)
            or type(raw.get("schema_version")) is not int
            or raw.get("schema_version") != _SCHEMA_VERSION
            or not isinstance(raw.get("profile_id"), str)
        ):
            raise ValueError("Unsupported archive item schema")
        archived_at = raw.get("archived_at")
        if isinstance(archived_at, bool) or not isinstance(archived_at, (int, float)):
            raise ValueError("Invalid archive timestamp")
        try:
            archived_at = float(archived_at)
        except (OverflowError, ValueError) as exc:
            raise ValueError("Invalid archive timestamp") from exc
        if not math.isfinite(archived_at) or archived_at < 0:
            raise ValueError("Invalid archive timestamp")
        assistant_name = raw.get("assistant_name")
        if assistant_name is not None and (
            not isinstance(assistant_name, str) or not assistant_name.strip()
        ):
            raise ValueError("Invalid archived assistant name")
        profile_id = raw["profile_id"]
        snapshot = {
            "schema_version": 1,
            "profile_id": profile_id,
            "sessions": [raw.get("session")],
        }
        self._profile_folder(profile_id)
        sessions = self._validator._decode_snapshot(profile_id, snapshot)
        if len(sessions) != 1:
            raise ValueError("Archive item must contain exactly one conversation")
        if (
            path.parent.name != self._profile_folder(profile_id)
            or path.stem != sessions[0].session_id
        ):
            raise ValueError("Archive path does not match its conversation identity")
        return ArchivedConversation(sessions[0], archived_at, path, assistant_name)

    def archive(
        self, session: AssistantSession, *, assistant_name: str | None = None
    ) -> ArchivedConversation:
        """Write, reopen and validate a copy; never delete the live conversation."""
        row = self._validator._encode(session, session.profile_id)
        if assistant_name is not None and (
            not isinstance(assistant_name, str) or not assistant_name.strip()
        ):
            raise ValueError("assistant_name must be non-empty text")
        destination = self._path(session.profile_id, session.session_id)
        payload = json.dumps(
            {
                "schema_version": _SCHEMA_VERSION,
                "archived_at": time.time(),
                "profile_id": session.profile_id,
                "assistant_name": assistant_name,
                "session": row,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        if len(payload) > _MAX_ARCHIVE_BYTES:
            raise ValueError("Conversation is too large to archive")
        self._ensure_safe_directory(self._directory)
        self._ensure_safe_directory(destination.parent)

        # A prior archive may have succeeded even if the subsequent live
        # deletion failed. Treat an exact existing copy as an idempotent retry;
        # never overwrite a different archive for the same conversation ID.
        if destination.exists() or destination.is_symlink():
            if destination.is_symlink():
                raise ValueError("Refusing to reuse a symbolic-link archive entry")
            existing = self._decode(destination)
            if existing.session != session or existing.assistant_name != assistant_name:
                raise FileExistsError("A different archive already exists for this conversation")
            return existing

        reservation = (
            self._quota_manager.reserve(len(payload))
            if self._quota_manager is not None else None
        )
        try:
            if reservation is None:
                self._write_new(destination, payload)
            else:
                with reservation:
                    self._write_new(destination, payload)
        except FileExistsError:
            # Another process may have published the same item after our
            # existence check. Re-open and verify it rather than overwriting.
            if destination.is_symlink():
                raise ValueError("Refusing to reuse a symbolic-link archive entry")
            existing = self._decode(destination)
            if existing.session == session and existing.assistant_name == assistant_name:
                return existing
            raise FileExistsError("A different archive already exists for this conversation")
        try:
            archived = self._decode(destination)
            if archived.session != session or archived.assistant_name != assistant_name:
                raise ValueError("Archive verification did not match the source conversation")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        return archived

    @staticmethod
    def _ensure_safe_directory(directory: Path) -> None:
        absolute = Path(os.path.abspath(directory))
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current = current / part
            try:
                current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise ValueError("Archive path component cannot be inspected") from exc
            if current.is_symlink():
                raise ValueError("Archive paths cannot traverse symbolic links")
        try:
            info = directory.lstat()
        except FileNotFoundError:
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            info = directory.lstat()
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Archive directories must be real directories, not symlinks")
        try:
            os.chmod(directory, 0o700)
        except OSError:
            pass

    @staticmethod
    def _write_new(destination: Path, payload: bytes) -> None:
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=".archive-",
                suffix=".tmp",
                dir=destination.parent,
                delete=False,
            ) as handle:
                temporary = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(temporary, 0o600)
            except OSError:
                pass
            # A hard link publishes a fully written file without replacing an
            # existing archive entry with the same conversation ID.
            os.link(temporary, destination)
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
        except FileExistsError:
            raise FileExistsError("This conversation already exists in the archive")
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass

    def list_archives(self, profile_id: str | None = None) -> tuple[ArchivedConversation, ...]:
        try:
            self._directory.lstat()
        except FileNotFoundError:
            return ()
        self._ensure_safe_directory(self._directory)
        profile_folder = self._profile_folder(profile_id) if profile_id is not None else None
        folders = (
            [self._directory / profile_folder]
            if profile_folder is not None
            else sorted(path for path in self._directory.iterdir() if path.is_dir() and not path.is_symlink())
        )
        entries = []
        for folder in folders:
            if folder.is_symlink() or not folder.exists():
                continue
            for path in sorted(folder.glob("*.json")):
                entries.append(self._decode(path))
        return tuple(sorted(entries, key=lambda item: -item.archived_at))

    def search(self, query: str, profile_id: str | None = None) -> tuple[ArchivedConversation, ...]:
        if not isinstance(query, str):
            raise ValueError("Search query must be text")
        needle = query.strip().casefold()
        if not needle:
            return self.list_archives(profile_id)
        matches = []
        for item in self.list_archives(profile_id):
            session = item.session
            haystack = " ".join(
                [session.title] + [message.content for message in session.messages]
            ).casefold()
            if needle in haystack:
                matches.append(item)
        return tuple(matches)

    def delete(self, session_id: str, profile_id: str, *, confirmed: bool = False) -> bool:
        """Permanently remove one archive entry only after explicit confirmation."""
        if confirmed is not True:
            raise PermissionError("Permanent archive deletion requires explicit confirmation")
        path = self._path(profile_id, session_id)
        self._ensure_safe_directory(self._directory)
        self._ensure_safe_directory(path.parent)
        if not path.exists() and not path.is_symlink():
            return False
        if path.is_symlink():
            raise ValueError("Refusing to delete a symbolic-link archive entry")
        path.unlink()
        if os.name != "nt":
            directory_fd = None
            try:
                directory_fd = os.open(path.parent, os.O_RDONLY)
                os.fsync(directory_fd)
            except OSError:
                pass
            finally:
                if directory_fd is not None:
                    os.close(directory_fd)
        return True

    @staticmethod
    def to_markdown(item: ArchivedConversation) -> str:
        session = item.session
        lines = [
            "# " + session.title,
            "",
            "- Assistant: " + (item.assistant_name or session.profile_id),
            "- Assistant profile: " + session.profile_id,
            "- Conversation ID: " + session.session_id,
            "- Created: " + str(session.created_at),
            "- Updated: " + str(session.updated_at),
            "- Archived: " + str(item.archived_at),
            "",
        ]
        for message in session.messages:
            speaker = "You" if message.role == "user" else "Assistant"
            lines.extend(("## " + speaker, "", message.content, ""))
        return "\n".join(lines)
