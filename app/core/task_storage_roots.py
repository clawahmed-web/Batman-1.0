"""Verified desktop task-storage roots for the read-only Library inventory.

The task workspace, generated reports, and task-history SQLite database have
separate owners and must be measured independently. This module only describes
their locations; it does not change retention, writer behavior, or quotas.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

from .unified_storage_inventory import StorageRootSpec


def _absolute_path(value: str | os.PathLike[str]) -> Path:
    """Make a path absolute without resolving/following its final symlink."""
    path = Path(value).expanduser()
    return Path(os.path.abspath(path))


def build_desktop_task_storage_roots(
    *,
    tasks_root: str | os.PathLike[str] | None = None,
    reports_root: str | os.PathLike[str] | None = None,
    history_database: str | os.PathLike[str] | None = None,
) -> tuple[StorageRootSpec, ...]:
    """Return usage-only specs for the three verified desktop task stores.

    Paths may be injected by tests or alternate hosts. Production defaults are
    taken from the same path helpers used by the desktop TaskEngine and
    TaskHistoryStore. No parent directory is registered, avoiding double-count
    of the task workspace and SQLite database.
    """
    if tasks_root is None or reports_root is None:
        from .tasks.desktop import reports_dir, tasks_dir
        tasks_root = tasks_root if tasks_root is not None else tasks_dir()
        reports_root = reports_root if reports_root is not None else reports_dir()

    if history_database is None:
        from .paths import data
        history_database = data("memory", "task_history.sqlite3")

    return (
        StorageRootSpec(
            root_id="task-workspace",
            label="Background task workspace",
            path=_absolute_path(tasks_root),
            quota_bytes=None,
            kind="directory",
        ),
        StorageRootSpec(
            root_id="task-reports",
            label="Background task reports",
            path=_absolute_path(reports_root),
            quota_bytes=None,
            kind="directory",
        ),
        StorageRootSpec(
            root_id="task-history-database",
            label="Assistant task history metadata",
            path=_absolute_path(history_database),
            quota_bytes=None,
            kind="file",
        ),
    )


def extend_inventory_roots(
    configured_roots: Iterable[StorageRootSpec],
    task_roots: Iterable[StorageRootSpec] | None = None,
) -> tuple[StorageRootSpec, ...]:
    """Combine existing roots with task roots, leaving overlap checks to service.

    UnifiedStorageInventoryService validates duplicate IDs and overlapping
    paths. Keeping that single validation authority avoids weaker parallel
    path-comparison logic here.
    """
    extra = tuple(task_roots if task_roots is not None else build_desktop_task_storage_roots())
    return tuple(configured_roots) + extra



def format_task_storage_inventory(inventory) -> list[str]:
    """Format read-only task-root measurements for the Storage Review summary."""
    rows: list[str] = []
    for root in inventory.roots:
        if root.status == "not_created":
            rows.append(f"{root.label}: not created · usage-only")
            continue
        if root.status != "measured" or root.measured_bytes is None:
            rows.append(f"{root.label}: usage unavailable · review required")
            continue
        detail = ", ".join(
            f"{name} {size / (1024 ** 2):.1f} MB"
            for name, size in root.category_bytes[:4]
        )
        count = root.entry_count
        suffix = f" · {count} item(s)" if count is not None else ""
        if detail:
            suffix += f" · By folder: {detail}"
        rows.append(
            f"{root.label}: {root.measured_bytes / (1024 ** 2):.2f} MB"
            f"{suffix} · usage-only"
        )
    if not inventory.complete:
        rows.append("Task storage inventory incomplete · unavailable roots need review")
    return rows
