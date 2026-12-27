"""Session storage for Adult Fantasy Mode, kept apart from the normal library.

Normal conversations live under the configured conversation root. The mode's
conversations live under ``<config>/explicit/sessions`` and open only while the
mode is unlocked. This module is the one place that builds either store, so a
misconfigured, moved or crafted root cannot make the two share a folder.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from core import adult_mode_storage as storage

MODE_PROFILE_PREFIX = "explicit-"
# The application's profile-id rule, so a mode profile can own its appearance too.
_PROFILE_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")


class AdultModeSessionError(storage.AdultModeStorageError):
    """The two conversation worlds would overlap."""


def _resolved(path) -> Path:
    return Path(os.path.realpath(Path(path).expanduser()))


def _overlaps(first: Path, second: Path) -> bool:
    return first == second or first in second.parents or second in first.parents


def assert_separate(directory) -> Path:
    """Refuse a normal-mode folder that touches the mode's storage."""
    candidate = _resolved(directory)
    mode_root = _resolved(storage.root())
    if _overlaps(candidate, mode_root):
        raise AdultModeSessionError(
            "Normal conversation storage cannot share a folder with Adult Fantasy Mode storage"
        )
    return candidate


def normal_store(directory, **options):
    """Build the normal conversation store, refusing any overlap first."""
    from core.assistant_session_store import AssistantSessionStore

    return AssistantSessionStore(assert_separate(directory), **options)


def mode_store():
    """The mode's own session store; a locked or inactive mode opens nothing."""
    storage.require_unlocked("open the mode's conversations")
    storage.prepare_directories()
    directory = storage.sessions_root()
    if not storage.is_explicit_path(directory):
        raise AdultModeSessionError("The mode's session folder is outside its root")
    from core.assistant_session_store import AssistantSessionStore

    return AssistantSessionStore(directory)


def profile_id(base: str) -> str:
    """A profile name inside the mode's own namespace."""
    if not isinstance(base, str) or not base.strip():
        raise AdultModeSessionError("A profile name is required")
    name = MODE_PROFILE_PREFIX + base.strip().lower().replace(" ", "-")
    if not _PROFILE_ID.fullmatch(name):
        raise AdultModeSessionError(
            "That profile name does not fit the mode's profile namespace"
        )
    return name
