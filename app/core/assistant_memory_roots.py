"""Read-only roots for per-assistant long-term memory and legacy memory backup.

Do not register the whole memory directory: task workspaces and task-history
SQLite live beside these stores and are measured by their own owners. The
per-profile memory directory and legacy shared JSON file are non-overlapping.
"""
from __future__ import annotations

import os
from pathlib import Path

from .unified_storage_inventory import StorageRootSpec


def build_assistant_memory_roots(
    *, memory_root: str | os.PathLike[str] | None = None,
) -> tuple[StorageRootSpec, ...]:
    """Register only source-verified assistant-memory paths, without migration."""
    if memory_root is None:
        from .paths import memory_dir
        memory_root = memory_dir()
    root = Path(os.path.abspath(Path(memory_root).expanduser()))
    return (
        StorageRootSpec(
            root_id="assistant-long-term-memory",
            label="Assistant long-term memory",
            path=root / "profiles",
            quota_bytes=None,
            kind="directory",
        ),
        StorageRootSpec(
            root_id="legacy-shared-memory",
            label="Legacy shared memory backup",
            path=root / "long_term.json",
            quota_bytes=None,
            kind="file",
        ),
    )


def format_assistant_memory_inventory(inventory) -> list[str]:
    """Format memory usage without implying retention or quota policy."""
    rows: list[str] = []
    for root in inventory.roots:
        if root.status == "not_created":
            rows.append(f"{root.label}: not created · usage-only")
        elif root.status != "measured" or root.measured_bytes is None:
            rows.append(f"{root.label}: usage unavailable · review required")
        else:
            rows.append(
                f"{root.label}: {root.measured_bytes / (1024 ** 2):.2f} MB"
                f" · {root.entry_count} item(s) · usage-only"
            )
    if not inventory.complete:
        rows.append("Assistant memory inventory incomplete · review required")
    return rows
