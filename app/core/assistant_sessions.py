"""Bounded, profile-isolated conversation sessions for interactive assistants.

This is a session-context foundation, not a desktop-window launcher or model
provider. UI and provider wiring must explicitly create a session and pass its
session ID; delegated AgentTaskRuntime jobs remain a separate workflow.
"""
from __future__ import annotations

import math
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Callable


_ALLOWED_ROLES = frozenset({"user", "assistant"})
_MAX_PROFILE_ID = 48
_MAX_SESSION_TITLE = 80
_MAX_MESSAGE_CHARS = 16_000


@dataclass(frozen=True)
class SessionMessage:
    role: str
    content: str
    created_at: float


@dataclass(frozen=True)
class AssistantSession:
    session_id: str
    profile_id: str
    title: str
    created_at: float
    updated_at: float
    closed_at: float | None
    messages: tuple[SessionMessage, ...]
    pinned: bool = False


class AssistantSessionRegistry:
    """Thread-safe in-memory session registry with strict profile boundaries.

    Session history remains separate from task history and profile memory. When an
    explicit store is supplied, each mutation is atomically persisted per profile.
    """

    def __init__(
        self,
        profile_exists: Callable[[str], bool] | None = None,
        *,
        max_sessions: int = 32,
        max_messages_per_session: int = 100,
        store=None,
        restore_profiles=None,
    ) -> None:
        if type(max_sessions) is not int or not 1 <= max_sessions <= 256:
            raise ValueError("max_sessions must be between 1 and 256")
        if type(max_messages_per_session) is not int or not 2 <= max_messages_per_session <= 2000:
            raise ValueError("max_messages_per_session must be between 2 and 2000")
        available_profiles = None
        if profile_exists is None:
            from core.assistant_profiles import initialize_profiles
            available_profiles = initialize_profiles()
            profile_exists = lambda profile_id: profile_id in available_profiles
        if not callable(profile_exists):
            raise ValueError("profile_exists must be callable")
        self._profile_exists = profile_exists
        self._max_sessions = max_sessions
        self._max_messages = max_messages_per_session
        self._sessions: dict[str, dict] = {}
        self._lock = threading.RLock()
        self._store = store
        if store is not None:
            if not callable(getattr(store, "load", None)) or not callable(getattr(store, "save", None)):
                raise ValueError("store must provide load and save operations")
            if restore_profiles is None:
                if available_profiles is None:
                    raise ValueError("restore_profiles is required with a custom profile validator")
                restore_profiles = tuple(available_profiles)
            seen_profiles = set()
            for raw_profile_id in restore_profiles:
                profile_id = self._require_profile(raw_profile_id)
                if profile_id in seen_profiles:
                    continue
                seen_profiles.add(profile_id)
                restored = store.load(profile_id)
                if self.total_sessions + len(restored) > self._max_sessions:
                    raise RuntimeError("Restored sessions exceed the configured session capacity")
                for session in restored:
                    if session.profile_id != profile_id or session.session_id in self._sessions:
                        raise ValueError("Restored session ownership or identity is invalid")
                    self._sessions[session.session_id] = {
                        "profile_id": profile_id,
                        "title": session.title,
                        "created_at": session.created_at,
                        "updated_at": session.updated_at,
                        "closed_at": session.closed_at,
                        "messages": list(session.messages),
                        "pinned": session.pinned,
                    }

    def refresh_profile_catalog(self, profile_ids) -> None:
        """Refresh the allowed profile set after a committed custom-profile removal."""
        allowed = frozenset(self._profile_id(value) for value in profile_ids)
        with self._lock:
            orphaned = {
                row["profile_id"] for row in self._sessions.values()
                if row["profile_id"] not in allowed
            }
            if orphaned:
                raise RuntimeError("Cannot refresh profiles while removed profiles still own live sessions")
            self._profile_exists = lambda profile_id: profile_id in allowed

    @property
    def capacity(self) -> int:
        """Configured global interactive-session capacity."""
        return self._max_sessions

    @property
    def total_sessions(self) -> int:
        """Current number of sessions across all assistant profiles."""
        with self._lock:
            return len(self._sessions)

    @staticmethod
    def _profile_id(value: str) -> str:
        if (not isinstance(value, str) or not value.strip()
                or len(value.strip()) > _MAX_PROFILE_ID):
            raise ValueError("Invalid assistant profile ID")
        return value.strip()

    def _require_profile(self, profile_id: str) -> str:
        profile_id = self._profile_id(profile_id)
        if not self._profile_exists(profile_id):
            raise KeyError("Assistant profile was not found")
        return profile_id

    @staticmethod
    def _session_id(value: str) -> str:
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 64:
            raise ValueError("Invalid session ID")
        return value.strip()

    @staticmethod
    def _title(value: str | None) -> str:
        if value is None:
            return "New conversation"
        if not isinstance(value, str):
            raise ValueError("Session title must be text")
        value = value.strip()
        if not value or len(value) > _MAX_SESSION_TITLE:
            raise ValueError("Session title must contain 1–80 characters")
        return value

    @staticmethod
    def _snapshot(session_id: str, row: dict) -> AssistantSession:
        return AssistantSession(
            session_id=session_id,
            profile_id=row["profile_id"],
            title=row["title"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            closed_at=row["closed_at"],
            messages=tuple(row["messages"]),
            pinned=bool(row.get("pinned", False)),
        )

    def _persist_profile(self, profile_id: str, *, preserve_backup: bool = True) -> None:
        """Durably replace one profile snapshot when persistence is configured."""
        if self._store is None:
            return
        sessions = [
            self._snapshot(session_id, row)
            for session_id, row in self._sessions.items()
            if row["profile_id"] == profile_id
        ]
        if preserve_backup:
            self._store.save(profile_id, sessions)
        else:
            self._store.save(profile_id, sessions, preserve_backup=False)

    @staticmethod
    def _copy_row(row: dict) -> dict:
        copied = dict(row)
        copied["messages"] = list(row["messages"])
        return copied

    def create(self, profile_id: str, *, title: str | None = None) -> AssistantSession:
        profile_id = self._require_profile(profile_id)
        title = self._title(title)
        now = time.time()
        session_id = uuid.uuid4().hex
        with self._lock:
            if len(self._sessions) >= self._max_sessions:
                raise RuntimeError("Interactive session limit reached")
            self._sessions[session_id] = {
                "profile_id": profile_id,
                "title": title,
                "created_at": now,
                "updated_at": now,
                "closed_at": None,
                "messages": [],
                "pinned": False,
            }
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions.pop(session_id, None)
                raise RuntimeError("Conversation could not be saved; no session was created") from exc
            return self._snapshot(session_id, self._sessions[session_id])

    def get(self, session_id: str, *, profile_id: str) -> AssistantSession:
        session_id = self._session_id(session_id)
        expected_profile = self._require_profile(profile_id)
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or (expected_profile is not None and row["profile_id"] != expected_profile):
                raise KeyError("Interactive session was not found")
            return self._snapshot(session_id, row)

    def list_sessions(self, *, profile_id: str) -> tuple[AssistantSession, ...]:
        expected_profile = self._require_profile(profile_id)
        with self._lock:
            rows = [
                self._snapshot(session_id, row)
                for session_id, row in self._sessions.items()
                if row["profile_id"] == expected_profile
            ]
        return tuple(sorted(rows, key=lambda item: (not item.pinned, -item.updated_at)))

    def append_message(
        self, session_id: str, profile_id: str, role: str, content: str
    ) -> AssistantSession:
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        if not isinstance(role, str) or role not in _ALLOWED_ROLES:
            raise ValueError("Only user and assistant messages are accepted")
        if (not isinstance(content, str) or not content.strip()
                or len(content) > _MAX_MESSAGE_CHARS):
            raise ValueError("Message must contain 1–16000 characters")
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                raise KeyError("Interactive session was not found for this assistant")
            if row["closed_at"] is not None:
                raise RuntimeError("Interactive session is closed")
            if len(row["messages"]) >= self._max_messages:
                raise RuntimeError("Interactive session history limit reached")
            previous = self._copy_row(row)
            row["messages"].append(SessionMessage(role, content, time.time()))
            row["updated_at"] = row["messages"][-1].created_at
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation could not be saved; message was not accepted") from exc
            return self._snapshot(session_id, row)

    def append_exchange(
        self, session_id: str, profile_id: str, user_content: str, assistant_content: str
    ) -> AssistantSession:
        """Append one complete user/assistant exchange atomically.

        If validation or the history bound fails, neither message is stored.
        """
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        for content in (user_content, assistant_content):
            if (not isinstance(content, str) or not content.strip()
                    or len(content) > _MAX_MESSAGE_CHARS):
                raise ValueError("Exchange messages must contain 1–16000 characters")
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                raise KeyError("Interactive session was not found for this assistant")
            if row["closed_at"] is not None:
                raise RuntimeError("Interactive session is closed")
            if len(row["messages"]) + 2 > self._max_messages:
                raise RuntimeError("Not enough history capacity for a complete exchange")
            previous = self._copy_row(row)
            now = time.time()
            row["messages"].extend((
                SessionMessage("user", user_content, now),
                SessionMessage("assistant", assistant_content, now),
            ))
            if row["title"] == "New conversation":
                first_line = user_content.strip().splitlines()[0].strip()
                if first_line:
                    row["title"] = first_line[:_MAX_SESSION_TITLE]
            row["updated_at"] = now
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation could not be saved; exchange was not accepted") from exc
            return self._snapshot(session_id, row)

    def rename(
        self, session_id: str, *, profile_id: str, title: str
    ) -> AssistantSession:
        """Rename one session without changing its owner or message history."""
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        title = self._title(title)
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                raise KeyError("Interactive session was not found for this assistant")
            previous = self._copy_row(row)
            row["title"] = title
            row["updated_at"] = time.time()
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation rename could not be saved") from exc
            return self._snapshot(session_id, row)

    def set_pinned(
        self, session_id: str, *, profile_id: str, pinned: bool
    ) -> AssistantSession:
        """Pin or unpin a conversation, enforcing its owning assistant profile."""
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        if type(pinned) is not bool:
            raise ValueError("pinned must be a boolean")
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                raise KeyError("Interactive session was not found for this assistant")
            previous = self._copy_row(row)
            row["pinned"] = pinned
            row["updated_at"] = time.time()
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation pin change could not be saved") from exc
            return self._snapshot(session_id, row)

    def clear_history(
        self, session_id: str, *, profile_id: str
    ) -> AssistantSession:
        """Remove transcript messages while preserving session identity and metadata."""
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                raise KeyError("Interactive session was not found for this assistant")
            previous = self._copy_row(row)
            row["messages"].clear()
            row["updated_at"] = time.time()
            try:
                self._persist_profile(profile_id, preserve_backup=False)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation history could not be cleared on disk") from exc
            return self._snapshot(session_id, row)

    def close(self, session_id: str, *, profile_id: str) -> AssistantSession:
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                raise KeyError("Interactive session was not found for this assistant")
            previous = self._copy_row(row)
            if row["closed_at"] is None:
                row["closed_at"] = time.time()
                row["updated_at"] = row["closed_at"]
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation close state could not be saved") from exc
            return self._snapshot(session_id, row)


    def restore_archived(self, session: AssistantSession) -> AssistantSession:
        """Restore one validated archived session without changing its identity."""
        if not isinstance(session, AssistantSession):
            raise ValueError("A validated archived conversation is required")
        profile_id = self._require_profile(session.profile_id)
        session_id = self._session_id(session.session_id)
        title = self._title(session.title)
        if (
            session.session_id != session_id
            or type(session.pinned) is not bool
            or not isinstance(session.messages, (tuple, list))
            or len(session.messages) > self._max_messages
        ):
            raise ValueError("Archived conversation metadata is invalid")
        for timestamp in (session.created_at, session.updated_at):
            if (
                isinstance(timestamp, bool)
                or not isinstance(timestamp, (int, float))
                or not math.isfinite(float(timestamp))
                or timestamp < 0
            ):
                raise ValueError("Archived conversation timestamp is invalid")
        if session.closed_at is not None and (
            isinstance(session.closed_at, bool)
            or not isinstance(session.closed_at, (int, float))
            or not math.isfinite(float(session.closed_at))
            or session.closed_at < 0
        ):
            raise ValueError("Archived conversation close timestamp is invalid")
        for message in session.messages:
            if (
                not isinstance(message, SessionMessage)
                or message.role not in _ALLOWED_ROLES
                or not isinstance(message.content, str)
                or not message.content.strip()
                or len(message.content) > _MAX_MESSAGE_CHARS
                or isinstance(message.created_at, bool)
                or not isinstance(message.created_at, (int, float))
                or not math.isfinite(float(message.created_at))
                or message.created_at < 0
            ):
                raise ValueError("Archived conversation contains an invalid message")

        with self._lock:
            if session_id in self._sessions:
                raise ValueError("This conversation is already active")
            if len(self._sessions) >= self._max_sessions:
                raise RuntimeError("Interactive session limit reached")
            self._sessions[session_id] = {
                "profile_id": profile_id,
                "title": title,
                "created_at": float(session.created_at),
                "updated_at": float(session.updated_at),
                "closed_at": (
                    float(session.closed_at) if session.closed_at is not None else None
                ),
                "messages": list(session.messages),
                "pinned": session.pinned,
            }
            try:
                self._persist_profile(profile_id)
            except Exception as exc:
                self._sessions.pop(session_id, None)
                raise RuntimeError("Archived conversation could not be restored") from exc
            return self._snapshot(session_id, self._sessions[session_id])

    def delete(self, session_id: str, *, profile_id: str) -> bool:
        """Delete one session only when the owning assistant ID is supplied."""
        session_id = self._session_id(session_id)
        profile_id = self._require_profile(profile_id)
        with self._lock:
            row = self._sessions.get(session_id)
            if row is None or row["profile_id"] != profile_id:
                return False
            previous = self._copy_row(row)
            del self._sessions[session_id]
            try:
                self._persist_profile(profile_id, preserve_backup=False)
            except Exception as exc:
                self._sessions[session_id] = previous
                raise RuntimeError("Conversation deletion could not be saved") from exc
            return True
