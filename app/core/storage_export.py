"""Stable, collision-resistant filenames for user-selected storage exports."""
from __future__ import annotations

import re
from pathlib import Path


_SAFE_COMPONENT = re.compile(r"[^a-z0-9_-]+")


def build_export_filename(kind: str, profile_id: str, source: str | Path,
                          session_id: str = "") -> str:
    """Return a bounded export name scoped to its owner and stable item identity.

    This helper only creates a name; callers must still use the verified transfer
    service, which refuses destination overwrites and validates managed roots.
    """
    if not isinstance(kind, str) or not isinstance(profile_id, str):
        raise ValueError("Export kind and assistant identity must be text")
    safe_kind = _SAFE_COMPONENT.sub("", kind.lower())
    safe_profile = _SAFE_COMPONENT.sub("", profile_id.lower())
    safe_session = _SAFE_COMPONENT.sub("", session_id.lower()) if isinstance(session_id, str) else ""
    if not safe_kind or not safe_profile:
        raise ValueError("Selected storage item has invalid export identity")
    if kind == "archive" and not safe_session:
        raise ValueError("Archived conversation export requires a session identity")
    source_path = Path(source)
    suffix = source_path.suffix
    stem = source_path.stem
    identity = f"batman-{safe_kind}-{safe_profile}"
    if safe_session:
        identity += f"-{safe_session}"
    prefix = identity + "-"
    max_stem = 240 - len(prefix) - len(suffix)
    if max_stem < 1:
        raise ValueError("Export identity leaves no room for a filename")
    stem = stem[:max_stem]
    return prefix + stem + suffix
