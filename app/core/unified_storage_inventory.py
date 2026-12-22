"""Read-only inventory across BATMAN's independently managed storage roots.

This service aggregates measurements without changing quota ownership or write
admission. Each root remains independently configured; totals are informational
and must not be treated as a single transferable quota.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .storage_quota import StorageEntry, StorageQuotaManager, StorageScanError


_UNLIMITED_FOR_SCAN = (1 << 63) - 1


@dataclass(frozen=True)
class StorageRootSpec:
    """One named storage root; quota_bytes=None means usage-only measurement."""

    root_id: str
    label: str
    path: str | os.PathLike[str]
    quota_bytes: int | None = None
    warning_ratio: float = 0.85

    def __post_init__(self) -> None:
        if not isinstance(self.root_id, str) or not self.root_id.strip():
            raise ValueError("root_id must be a non-empty string")
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("label must be a non-empty string")
        if not isinstance(self.path, (str, os.PathLike)) or not str(self.path).strip():
            raise ValueError("path must be a non-empty path")
        if self.quota_bytes is not None and (
            type(self.quota_bytes) is not int or self.quota_bytes <= 0
        ):
            raise ValueError("quota_bytes must be a positive integer or None")
        if (
            isinstance(self.warning_ratio, bool)
            or not isinstance(self.warning_ratio, (int, float))
            or not 0 < float(self.warning_ratio) <= 1
        ):
            raise ValueError("warning_ratio must be greater than 0 and at most 1")
        if not Path(self.path).expanduser().is_absolute():
            raise ValueError("storage roots must be absolute paths")


@dataclass(frozen=True)
class StorageRootInventory:
    root_id: str
    label: str
    path: str
    status: str
    measured_bytes: int | None
    quota_bytes: int | None
    remaining_bytes: int | None
    warning: bool | None
    full: bool | None
    category_bytes: tuple[tuple[str, int], ...]
    entries: tuple[StorageEntry, ...]
    error: str | None = None

    @property
    def entry_count(self) -> int | None:
        return len(self.entries) if self.measured_bytes is not None else None


@dataclass(frozen=True)
class UnifiedStorageInventory:
    roots: tuple[StorageRootInventory, ...]
    total_measured_bytes: int
    complete: bool

    @property
    def unavailable_root_ids(self) -> tuple[str, ...]:
        return tuple(root.root_id for root in self.roots if root.status == "unavailable")


class UnifiedStorageInventoryService:
    """Aggregate configured roots without following links or mutating data."""

    def __init__(self, roots: Iterable[StorageRootSpec]) -> None:
        self._roots = tuple(roots)
        ids = [root.root_id for root in self._roots]
        if len(ids) != len(set(ids)):
            raise ValueError("storage root IDs must be unique")

        resolved = []
        for spec in self._roots:
            path = Path(spec.path).expanduser().absolute()
            try:
                canonical = path.resolve(strict=False)
            except OSError as exc:
                raise ValueError("storage root path cannot be resolved") from exc
            resolved.append((spec.root_id, canonical))
        for index, (left_id, left) in enumerate(resolved):
            for right_id, right in resolved[index + 1:]:
                if left == right or left in right.parents or right in left.parents:
                    raise ValueError(
                        f"storage roots {left_id!r} and {right_id!r} overlap"
                    )

    def scan(self) -> UnifiedStorageInventory:
        results = []
        for spec in self._roots:
            path = Path(spec.path).expanduser().absolute()
            quota = spec.quota_bytes or _UNLIMITED_FOR_SCAN
            try:
                manager = StorageQuotaManager(
                    path, quota, warning_ratio=spec.warning_ratio
                )
                audit = manager.audit()
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    status = "not_created"
                else:
                    if path.is_symlink() or not path.is_dir():
                        raise StorageScanError("Storage root is not a safe directory")
                    status = "measured"

                usage = audit.usage
                results.append(StorageRootInventory(
                    root_id=spec.root_id,
                    label=spec.label,
                    path=str(path),
                    status=status,
                    measured_bytes=usage.used_bytes,
                    quota_bytes=spec.quota_bytes,
                    remaining_bytes=(
                        max(0, spec.quota_bytes - usage.used_bytes - usage.reserved_bytes)
                        if spec.quota_bytes is not None else None
                    ),
                    warning=usage.warning if spec.quota_bytes is not None else None,
                    full=usage.full if spec.quota_bytes is not None else None,
                    category_bytes=audit.category_bytes,
                    entries=audit.entries,
                ))
            except (OSError, ValueError, RuntimeError) as exc:
                results.append(StorageRootInventory(
                    root_id=spec.root_id,
                    label=spec.label,
                    path=str(path),
                    status="unavailable",
                    measured_bytes=None,
                    quota_bytes=spec.quota_bytes,
                    remaining_bytes=None,
                    warning=None,
                    full=None,
                    category_bytes=(),
                    entries=(),
                    error=type(exc).__name__,
                ))

        roots = tuple(results)
        measured = sum(
            root.measured_bytes or 0
            for root in roots
            if root.status in {"measured", "not_created"}
        )
        return UnifiedStorageInventory(
            roots=roots,
            total_measured_bytes=measured,
            complete=all(root.status != "unavailable" for root in roots),
        )
