"""Verified, explicit copy/move of one managed storage item to another drive.

This service never chooses items for the user. Callers must pass an exact
source path after an explicit selection. A move publishes and verifies the
destination before unlinking the source; every failure before that point keeps
the original intact.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path


class StorageItemTransferError(RuntimeError):
    """A selected item could not be safely copied or moved."""


@dataclass(frozen=True)
class StorageItemTransferResult:
    source: str
    destination: str
    operation: str
    bytes_copied: int
    sha256: str
    source_retained: bool


class StorageItemTransferService:
    """Transfer a single regular file selected from explicitly managed roots."""

    def __init__(self, allowed_roots, *, quota_manager=None):
        roots = tuple(Path(item).expanduser().absolute() for item in allowed_roots)
        if not roots:
            raise ValueError("At least one managed source root is required")
        for root in roots:
            self._reject_symlink_components(root)
            if root.exists() and not root.is_dir():
                raise ValueError("Managed source roots must be directories")
        if quota_manager is not None:
            reserve = getattr(quota_manager, "reserve", None)
            quota_root = getattr(quota_manager, "root", None)
            if not callable(reserve) or quota_root is None:
                raise ValueError("quota_manager must provide root and reserve")
        self._roots = roots
        self._quota_manager = quota_manager

    @staticmethod
    def _reject_symlink_components(path: Path) -> None:
        absolute = Path(os.path.abspath(path))
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise StorageItemTransferError(
                    "Could not inspect a storage path component"
                ) from exc
            if stat.S_ISLNK(info.st_mode):
                raise StorageItemTransferError(
                    "Storage transfers cannot traverse symbolic links"
                )

    @staticmethod
    def _digest(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _within(root: Path, item: Path) -> bool:
        return root == item or root in item.parents

    @staticmethod
    def _fsync_directory(path: Path) -> None:
        if os.name == "nt":
            return
        descriptor = None
        try:
            descriptor = os.open(path, os.O_RDONLY)
            os.fsync(descriptor)
        except OSError:
            pass
        finally:
            if descriptor is not None:
                os.close(descriptor)

    def transfer(self, source, destination, *, operation="copy"):
        """Copy or move one selected regular file; destination must not exist.

        For a move, the original is removed only after the destination has
        been atomically published and its bytes verified. If source removal
        fails, both copies are retained and the result reports that fact.
        """
        if operation not in ("copy", "move"):
            raise ValueError("operation must be copy or move")
        raw_source = Path(source).expanduser().absolute()
        raw_destination = Path(destination).expanduser()
        if not raw_destination.is_absolute() or ".." in raw_destination.parts:
            raise ValueError("Destination must be absolute and cannot traverse parents")
        target = Path(os.path.abspath(raw_destination))
        self._reject_symlink_components(raw_source)
        self._reject_symlink_components(target)
        try:
            info = raw_source.lstat()
        except OSError as exc:
            raise StorageItemTransferError("Selected source cannot be inspected") from exc
        if not stat.S_ISREG(info.st_mode) or raw_source.is_symlink():
            raise StorageItemTransferError("Only regular, non-symbolic-link files can be transferred")
        source_root = None
        for root in self._roots:
            resolved_root = Path(os.path.abspath(root))
            if self._within(resolved_root, raw_source):
                source_root = resolved_root
                break
        if source_root is None:
            raise StorageItemTransferError("Selected source is outside the managed storage roots")
        if not raw_source.exists():
            raise StorageItemTransferError("Selected source no longer exists")
        parent = target.parent
        if not parent.exists() or not parent.is_dir():
            raise StorageItemTransferError("Destination parent directory must already exist")
        if target == raw_source or target.exists() or target.is_symlink():
            raise StorageItemTransferError("Destination already exists or matches the source")
        if self._within(raw_source.parent, target) or self._within(target.parent, raw_source):
            raise StorageItemTransferError("Source and destination paths overlap, or the destination is outside the managed roots")
        if self._quota_manager is not None:
            quota_root = Path(self._quota_manager.root).expanduser().absolute()
            if not self._within(quota_root, target):
                raise StorageItemTransferError(
                    "Destination is outside the configured destination quota root"
                )
        try:
            free = shutil.disk_usage(parent).free
        except OSError as exc:
            raise StorageItemTransferError("Could not inspect destination free space") from exc
        if free < info.st_size:
            raise StorageItemTransferError("Insufficient destination free space")
        original_identity = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        reservation = (
            self._quota_manager.reserve(info.st_size)
            if self._quota_manager is not None else None
        )
        if reservation is None:
            from contextlib import nullcontext
            reservation = nullcontext()
        staging = None
        published = False
        try:
            with reservation:
                descriptor, name = tempfile.mkstemp(
                    prefix=".batman-item-transfer-", suffix=".tmp", dir=parent
                )
                staging = Path(name)
                try:
                    with os.fdopen(descriptor, "wb") as output, raw_source.open("rb") as input_file:
                        shutil.copyfileobj(input_file, output, length=1024 * 1024)
                        output.flush()
                        os.fsync(output.fileno())
                    shutil.copystat(raw_source, staging, follow_symlinks=False)
                    after_copy = raw_source.lstat()
                    identity_after = (
                        after_copy.st_dev, after_copy.st_ino,
                        after_copy.st_size, after_copy.st_mtime_ns,
                    )
                    if identity_after != original_identity:
                        raise StorageItemTransferError("Source changed during transfer")
                    source_hash = self._digest(raw_source)
                    destination_hash = self._digest(staging)
                    final_source = raw_source.lstat()
                    final_identity = (
                        final_source.st_dev, final_source.st_ino,
                        final_source.st_size, final_source.st_mtime_ns,
                    )
                    if (
                        source_hash != destination_hash
                        or staging.stat().st_size != info.st_size
                        or final_identity != original_identity
                    ):
                        raise StorageItemTransferError(
                            "Destination failed SHA-256 or source-stability verification"
                        )
                    try:
                        # A hard-link publication is atomic and refuses to
                        # overwrite an item created concurrently at the target.
                        os.link(staging, target)
                    except FileExistsError as exc:
                        raise StorageItemTransferError(
                            "Destination appeared during transfer; nothing was overwritten"
                        ) from exc
                    except OSError as exc:
                        raise StorageItemTransferError(
                            "Filesystem cannot safely publish the verified destination"
                        ) from exc
                    published = True
                    staging.unlink()
                    staging = None
                    self._fsync_directory(parent)
                    if operation == "move":
                        current = raw_source.lstat()
                        current_identity = (
                            current.st_dev, current.st_ino,
                            current.st_size, current.st_mtime_ns,
                        )
                        if current_identity != original_identity or self._digest(raw_source) != source_hash:
                            # Publication already succeeded. Report the verified
                            # destination and retained source as a recoverable
                            # partial move instead of making the UI label it as
                            # "not moved" (which would hide the extra copy).
                            return StorageItemTransferResult(
                                str(raw_source), str(target), operation,
                                info.st_size, source_hash, True,
                            )
                        try:
                            raw_source.unlink()
                            self._fsync_directory(raw_source.parent)
                        except OSError:
                            return StorageItemTransferResult(
                                str(raw_source), str(target), operation,
                                info.st_size, source_hash, True,
                            )
                finally:
                    if staging is not None:
                        try:
                            staging.unlink()
                        except OSError:
                            pass
            return StorageItemTransferResult(
                str(raw_source), str(target), operation,
                info.st_size, source_hash, operation != "move" or raw_source.exists(),
            )
        except StorageItemTransferError:
            raise
        except (OSError, ValueError) as exc:
            if published and operation == "move":
                raise StorageItemTransferError(
                    "Destination was published and verified; original was retained"
                ) from exc
            raise StorageItemTransferError("Selected item transfer failed; original was retained") from exc
