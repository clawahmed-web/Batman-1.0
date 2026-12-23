"""Verified usage-only inventory for assistant profiles, Personas and avatars.

All currently inspected profile/persona/avatar stores live beneath config_dir().
Registering that directory once avoids counting its nested avatar and model
subdirectories more than once. This is measurement only; it does not assign a
quota or alter any stored data.
"""
from __future__ import annotations

import os
from pathlib import Path

from .unified_storage_inventory import StorageRootSpec


def build_profile_persona_avatar_roots(
    *, config_root: str | os.PathLike[str] | None = None,
) -> tuple[StorageRootSpec, ...]:
    """Return the single verified configuration root for persistent identities.

    Source-verified contents include batman_profiles.json, the saved Persona
    library, per-assistant avatar appearance files, VRM models and accessory
    catalogs. The root is intentionally not split into nested children because
    doing so would create overlapping measurements.
    """
    if config_root is None:
        from .paths import config_dir
        config_root = config_dir()
    path = Path(os.path.abspath(Path(config_root).expanduser()))
    return (
        StorageRootSpec(
            root_id="assistant-config-library",
            label="Assistant profiles, Personas and avatar assets",
            path=path,
            quota_bytes=None,
            kind="directory",
        ),
    )


def format_profile_storage_inventory(inventory) -> list[str]:
    """Format profile/Persona/avatar usage without implying quota ownership."""
    rows: list[str] = []
    for root in inventory.roots:
        if root.status == "not_created":
            rows.append(f"{root.label}: not created · usage-only")
        elif root.status != "measured" or root.measured_bytes is None:
            rows.append(f"{root.label}: usage unavailable · review required")
        else:
            detail = ", ".join(
                f"{name} {size / (1024 ** 2):.1f} MB"
                for name, size in root.category_bytes[:4]
            )
            suffix = f" · By folder: {detail}" if detail else ""
            rows.append(
                f"{root.label}: {root.measured_bytes / (1024 ** 2):.2f} MB"
                f" · {root.entry_count} item(s){suffix} · usage-only"
            )
    if not inventory.complete:
        rows.append("Profile/Persona/avatar inventory incomplete · review required")
    return rows
