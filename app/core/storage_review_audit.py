"""One overlap-checked, read-only audit across BATMAN storage categories.

The aggregate is informational: configured per-root quotas remain independently
owned, and roots without a quota are reported as usage-only. An incomplete scan
is never presented as a complete total.
"""
from __future__ import annotations

from .assistant_memory_roots import build_assistant_memory_roots
from .profile_storage_roots import build_profile_persona_avatar_roots
from .task_storage_roots import build_desktop_task_storage_roots
from .unified_storage_inventory import (
    StorageRootSpec,
    UnifiedStorageInventory,
    UnifiedStorageInventoryService,
)


def build_storage_review_roots(
    settings,
    *,
    task_roots=None,
    profile_roots=None,
    memory_roots=None,
) -> tuple[StorageRootSpec, ...]:
    """Combine configured Library roots and verified usage-only roots.

    The unified inventory service is the single authority for overlap checks.
    Missing optional roots are omitted rather than represented as zero usage.
    """
    roots = []
    configured = (
        ("conversations", "Conversations", "conversation_root", "conversation_quota_bytes"),
        ("archive", "Archive", "archive_root", "archive_quota_bytes"),
        ("backups", "Backups", "backup_root", "backup_quota_bytes"),
    )
    warning_ratio = getattr(settings, "warning_ratio", 0.85)
    for root_id, label, path_attr, quota_attr in configured:
        path = getattr(settings, path_attr, None)
        if not path:
            continue
        quota = getattr(settings, quota_attr, None)
        roots.append(StorageRootSpec(
            root_id=root_id,
            label=label,
            path=path,
            quota_bytes=quota,
            warning_ratio=warning_ratio,
            kind="directory",
        ))

    roots.extend(tuple(task_roots) if task_roots is not None else build_desktop_task_storage_roots())
    roots.extend(tuple(profile_roots) if profile_roots is not None else build_profile_persona_avatar_roots())
    roots.extend(tuple(memory_roots) if memory_roots is not None else build_assistant_memory_roots())
    return tuple(roots)


def scan_storage_review_inventory(
    settings,
    *,
    task_roots=None,
    profile_roots=None,
    memory_roots=None,
) -> UnifiedStorageInventory:
    """Scan all known categories; overlapping roots fail closed before scanning."""
    roots = build_storage_review_roots(
        settings,
        task_roots=task_roots,
        profile_roots=profile_roots,
        memory_roots=memory_roots,
    )
    return UnifiedStorageInventoryService(roots).scan()


def format_storage_review_total(inventory: UnifiedStorageInventory) -> str:
    """Show a complete total only when every configured root was measured."""
    measured = inventory.total_measured_bytes / (1024 ** 2)
    total_roots = len(inventory.roots)
    measured_roots = sum(
        root.status in {"measured", "not_created"} for root in inventory.roots
    )
    quota_roots = sum(root.quota_bytes is not None for root in inventory.roots)
    usage_only_roots = total_roots - quota_roots

    if inventory.complete:
        return (
            f"TOTAL MEASURED STORAGE: {measured:.2f} MB across {total_roots} roots "
            f"({quota_roots} with configured quota values, {usage_only_roots} usage-only). "
            "This is an inventory total, not one shared quota."
        )

    unavailable = ", ".join(
        root.label for root in inventory.roots if root.status == "unavailable"
    )
    return (
        f"PARTIAL STORAGE MEASUREMENT: {measured:.2f} MB across "
        f"{measured_roots}/{total_roots} measurable roots. "
        f"Not a complete total; unavailable: {unavailable or 'unknown roots'}."
    )


__all__ = [
    "build_storage_review_roots",
    "format_storage_review_total",
    "scan_storage_review_inventory",
]
