"""Read-only, item-level review of assistant profile, Persona and avatar assets.

This view is deliberately inventory-only. It does not export, move, delete or
rewrite configuration files; each asset type must receive a separately
verified, domain-owned action before it becomes actionable.
"""
from __future__ import annotations

from os import PathLike

from .profile_storage_roots import build_profile_persona_avatar_roots
from .unified_storage_inventory import StorageRootInventory, UnifiedStorageInventoryService


def scan_profile_asset_inventory(
    *, config_root: str | PathLike[str] | None = None,
) -> StorageRootInventory:
    """Return one safe item-level snapshot without creating or migrating data."""
    roots = build_profile_persona_avatar_roots(config_root=config_root)
    inventory = UnifiedStorageInventoryService(roots).scan()
    if len(inventory.roots) != 1:
        raise RuntimeError("Assistant asset inventory must contain exactly one configuration root")
    return inventory.roots[0]


__all__ = ["scan_profile_asset_inventory"]
