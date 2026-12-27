"""Storage boundary for Adult Fantasy Mode.

Everything the mode stores lives under one root that Normal Mode never reads:
``<config>/explicit``. This module owns that root and the checks that keep the
two worlds apart:

* the mode's sessions, archives and exports are written under the explicit root;
* a normal listing filters them out even if a path leaks in;
* reading or exporting mode data requires the mode to be unlocked;
* a path that resolves outside the explicit root is refused, so a crafted entry
  cannot point Normal Mode at mode data or the other way round.

It stores no secrets; the password lives in ``core.adult_mode``.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Optional

from core import adult_mode

EXPLICIT_DIR_NAME = "explicit"


class AdultModeStorageError(RuntimeError):
    """The operation would cross the boundary between the two modes."""


def _config_dir() -> Path:
    from core.paths import config_dir

    return Path(config_dir())


def root() -> Path:
    """The single root that holds every file belonging to the mode."""
    return _config_dir() / EXPLICIT_DIR_NAME


def sessions_root() -> Path:
    return root() / "sessions"


def archives_root() -> Path:
    return root() / "archive"


def exports_root() -> Path:
    return root() / "exports"


def _resolved(path: Path) -> Path:
    return Path(os.path.realpath(path))


def is_explicit_path(path: Path) -> bool:
    """True when the path lives under the explicit root."""
    candidate = _resolved(path)
    base = _resolved(root())
    return candidate == base or base in candidate.parents


def require_inside_root(path: Path) -> Path:
    """Return the path only when it is inside the explicit root."""
    if not is_explicit_path(path):
        raise AdultModeStorageError("That path is outside Adult Fantasy Mode storage")
    return Path(path)


def require_unlocked(action: str = "read") -> None:
    """Refuse reads and exports of mode data while the mode is locked."""
    status = adult_mode.status()
    if not status["activated"]:
        raise AdultModeStorageError(f"Cannot {action}: Adult Fantasy Mode is not activated")
    if status["state"] != adult_mode.STATE_UNLOCKED:
        raise AdultModeStorageError(f"Cannot {action}: Adult Fantasy Mode is locked")


def prepare_directories() -> None:
    """Create the mode's directories private to the owner."""
    for directory in (root(), sessions_root(), archives_root(), exports_root()):
        directory.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(directory, 0o700)
        except OSError:
            pass


def filter_visible(items: Iterable, key=lambda item: item) -> list:
    """Drop anything that belongs to the mode.

    Normal Mode surfaces pass their rows through this, so a leaked path can never
    surface a private session title, preview or transcript snippet.
    """
    visible = []
    for item in items:
        try:
            path = key(item)
        except Exception:  # a row we cannot inspect is not shown
            continue
        if path is None:
            visible.append(item)
            continue
        if not is_explicit_path(Path(path)):
            visible.append(item)
    return visible


def assert_owner(owner: Optional[str], expected: Optional[str]) -> None:
    """Mode data belongs to one profile; anything else is refused."""
    if owner is None or expected is None or owner != expected:
        raise AdultModeStorageError(
            "Adult Fantasy Mode data belongs to its own profile only"
        )
