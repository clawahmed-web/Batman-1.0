"""Verified export of one reviewed desktop task bundle."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path

from core.task_bundle_review import TaskBundleReviewService


def _safe_regular_source(root: Path, relative: str) -> tuple[Path, os.stat_result]:
    rel = Path(relative)
    if rel.is_absolute() or not rel.parts or any(part in {"", ".", ".."} for part in rel.parts):
        raise ValueError("unsafe bundle-relative path")
    current = root
    for part in rel.parts[:-1]:
        current = current / part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("bundle path contains an unsafe directory")
    source = current / rel.parts[-1]
    info = source.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise OSError("bundle item is not a regular file")
    return source, info


def _copy_and_hash(source: Path, expected: os.stat_result, destination: Path) -> str:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(source, flags)
    digest = hashlib.sha256()
    try:
        actual = os.fstat(fd)
        if not stat.S_ISREG(actual.st_mode):
            raise OSError("source changed to a non-regular file")
        if (actual.st_dev, actual.st_ino, actual.st_size, actual.st_mtime_ns) != (
            expected.st_dev, expected.st_ino, expected.st_size, expected.st_mtime_ns
        ):
            raise OSError("source changed after inventory")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(fd, "rb", closefd=False) as source_stream, destination.open("xb") as target:
            while True:
                block = source_stream.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
                target.write(block)
            target.flush()
            os.fsync(target.fileno())
        source_hash = digest.hexdigest()
        target_hash = hashlib.sha256(destination.read_bytes()).hexdigest()
        if source_hash != target_hash or destination.stat().st_size != expected.st_size:
            raise OSError("export verification failed")
        return source_hash
    finally:
        os.close(fd)


class TaskBundleExportService:
    """Export a terminal, clean task bundle without overwriting any destination."""

    def __init__(self, tasks_root: str | os.PathLike[str],
                 reports_root: str | os.PathLike[str]) -> None:
        self.tasks_root = Path(os.path.abspath(Path(tasks_root).expanduser()))
        self.reports_root = Path(os.path.abspath(Path(reports_root).expanduser()))
        self.review = TaskBundleReviewService(self.tasks_root, self.reports_root)

    def export(self, task_id: str, destination_root: str | os.PathLike[str]) -> Path:
        inventory = self.review.scan()
        bundle = next((item for item in inventory.bundles if item.task_id == task_id), None)
        if bundle is None:
            raise ValueError("task bundle was not found")
        if bundle.active:
            raise ValueError("active tasks cannot be exported as a consistent bundle")
        if bundle.review_required or not inventory.complete:
            raise ValueError("task bundle has unresolved inventory issues")

        destination = Path(os.path.abspath(Path(destination_root).expanduser()))
        info = destination.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("export destination must be an existing safe directory")
        target = destination / f"task-{bundle.task_id}"
        if target.exists() or target.is_symlink():
            raise FileExistsError("export destination already contains this task bundle")

        stage = Path(tempfile.mkdtemp(prefix=f".task-{bundle.task_id}.export-", dir=destination))
        manifest_items = []
        try:
            for item in bundle.files:
                if item.role == "generated-report":
                    root = self.reports_root
                    namespace = "task-reports"
                else:
                    root = self.tasks_root
                    namespace = "task-workspace"
                source, source_info = _safe_regular_source(root, item.relative_path)
                relative = Path(namespace) / item.relative_path
                output = stage / relative
                digest = _copy_and_hash(source, source_info, output)
                manifest_items.append({
                    "storage_root": namespace,
                    "path": relative.as_posix(),
                    "role": item.role,
                    "size_bytes": source_info.st_size,
                    "sha256": digest,
                })

            manifest = {
                "format": "batman-task-bundle-export-v1",
                "task_id": bundle.task_id,
                "title": bundle.title,
                "assistant": bundle.assistant,
                "status": bundle.status,
                "created_at": bundle.created_at,
                "finished_at": bundle.finished_at,
                "measured_bytes": bundle.measured_bytes,
                "files": manifest_items,
                "verification": "sha256 source/destination match",
            }
            manifest_path = stage / "manifest.json"
            with manifest_path.open("x", encoding="utf-8") as stream:
                json.dump(manifest, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())

            if target.exists() or target.is_symlink():
                raise FileExistsError("export destination appeared during export")
            os.replace(stage, target)
            return target
        except Exception:
            shutil.rmtree(stage, ignore_errors=True)
            raise
