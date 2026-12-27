"""Appearance storage for Adult Fantasy Mode, kept out of the normal library.

A mode profile's avatar and appearance files live under
``<config>/explicit/appearance`` and open only while the mode is unlocked, so the
normal appearance screens never list them. The normal appearance root is refused
when it touches the mode's root, in either direction.
"""
from __future__ import annotations

import os
from pathlib import Path

from core import adult_mode_sessions as sessions, adult_mode_storage as storage

APPEARANCE_DIR_NAME = "appearance"


class AdultModeAppearanceError(storage.AdultModeStorageError):
    """The two appearance worlds would overlap."""


def _resolved(path) -> Path:
    return Path(os.path.realpath(Path(path).expanduser()))


def _overlaps(first: Path, second: Path) -> bool:
    return first == second or first in second.parents or second in first.parents


def root() -> Path:
    """The only folder that holds a mode profile's appearance."""
    return storage.root() / APPEARANCE_DIR_NAME


def assert_separate(directory) -> Path:
    """Refuse a normal-mode appearance folder that touches the mode's storage."""
    candidate = _resolved(directory)
    mode_root = _resolved(storage.root())
    if _overlaps(candidate, mode_root):
        raise AdultModeAppearanceError(
            "Normal appearance storage cannot share a folder with Adult Fantasy Mode storage"
        )
    return candidate


def mode_store(allowed_profiles):
    """The mode's own appearance store; a locked or inactive mode opens nothing."""
    storage.require_unlocked("open the mode's appearance")
    profiles = tuple(allowed_profiles or ())
    if not profiles or any(
        not isinstance(value, str) or not value.startswith(sessions.MODE_PROFILE_PREFIX)
        for value in profiles
    ):
        raise AdultModeAppearanceError(
            "The mode's appearance belongs to the mode's own profiles only"
        )
    directory = root()
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass
    if not storage.is_explicit_path(directory):
        raise AdultModeAppearanceError("The mode's appearance folder is outside its root")
    from core.avatar_model_store import AvatarModelStore

    return AvatarModelStore(root=directory, allowed_profiles=profiles)


def profile_store(allowed_profiles):
    """The mode's own appearance registry; Normal Mode never reads it."""
    storage.require_unlocked("open the mode's appearance")
    profiles = tuple(allowed_profiles or ())
    if not profiles or any(
        not isinstance(value, str) or not value.startswith(sessions.MODE_PROFILE_PREFIX)
        for value in profiles
    ):
        raise AdultModeAppearanceError(
            "The mode's appearance belongs to the mode's own profiles only"
        )
    directory = root()
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass
    from core.avatar_profiles import AvatarProfileStore

    return AvatarProfileStore(directory, allowed_profiles=profiles, mode_owned=True)


def visible(items, key=lambda item: item) -> list:
    """Drop any row that belongs to the mode's appearance folder."""
    return storage.filter_visible(items, key=key)
