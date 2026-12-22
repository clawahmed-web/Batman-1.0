"""Reversible, explicitly confirmed deletion of terminal task bundles."""
from __future__ import annotations

import json
import os
import shutil
import stat
import time
from pathlib import Path

from core.task_bundle_review import TaskBundleReviewService, _safe_task_id

_TERMINAL = {"done", "failed", "cancelled"}


def _safe_root(root: Path) -> None:
    current = Path(root.anchor)
    for part in root.parts[1:]:
        current = current / part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("storage root contains an unsafe path component")


def _safe_relative(value: str, *, allow_quarantine: bool = False) -> Path:
    path = Path(value)
    if (
        path.is_absolute()
        or not path.parts
        or any(p in {"", ".", ".."} for p in path.parts)
        or (path.parts[0] == ".batman-deleted-tasks" and not allow_quarantine)
    ):
        raise ValueError("unsafe task artifact path")
    return path


def _ensure_safe_dirs(root: Path, relative: Path) -> Path:
    """Create missing directories one component at a time without following links."""
    current = root
    for part in relative.parts:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            current.mkdir()
            info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("directory path contains an unsafe component")
    return current


def _safe_file(root: Path, relative: Path) -> Path:
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("task artifact contains an unsafe directory")
    target = current / relative.parts[-1]
    info = target.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise OSError("task artifact is not a regular file")
    return target


class TaskBundleDeleteService:
    """Move a selected terminal task bundle to reversible Deleted Items quarantine."""

    def __init__(self, tasks_root, reports_root, *, task_engine=None):
        self.tasks_root = Path(os.path.abspath(Path(tasks_root).expanduser()))
        self.reports_root = Path(os.path.abspath(Path(reports_root).expanduser()))
        self.task_engine = task_engine
        self.review = TaskBundleReviewService(self.tasks_root, self.reports_root)

    def _engine_guard(self, task_id: str):
        engine = self.task_engine
        if engine is None:
            return None
        engine._lock.acquire()
        store = engine.store
        store._lock.acquire()
        worker = engine._workers.get(task_id)
        if worker is not None and worker.is_alive():
            store._lock.release()
            engine._lock.release()
            raise ValueError("task worker is still active")
        cached = store._tasks.get(task_id)
        if cached and cached.get("status") not in _TERMINAL:
            store._lock.release()
            engine._lock.release()
            raise ValueError("task is not in a terminal state")
        return engine, store

    @staticmethod
    def _release_guard(guard):
        if guard is not None:
            engine, store = guard
            store._lock.release()
            engine._lock.release()

    def delete(self, task_id: str, *, confirmed: bool = False) -> Path:
        if confirmed is not True:
            raise PermissionError("explicit user confirmation is required")
        task_id = _safe_task_id(task_id)
        if task_id is None:
            raise ValueError("invalid task ID")

        guard = self._engine_guard(task_id)
        try:
            inventory = self.review.scan()
            bundle = next((b for b in inventory.bundles if b.task_id == task_id), None)
            if bundle is None:
                raise ValueError("task bundle was not found")
            if bundle.status not in _TERMINAL or bundle.active:
                raise ValueError("only terminal tasks can be moved to Deleted Items")
            if bundle.review_required or not inventory.complete:
                raise ValueError("task bundle has unresolved inventory issues")

            roots = {"task-workspace": self.tasks_root, "task-reports": self.reports_root}
            used_namespaces = {
                "task-reports" if item.role == "generated-report" else "task-workspace"
                for item in bundle.files
            }
            for namespace in used_namespaces:
                _safe_root(roots[namespace])
            report_paths = {
                item.relative_path for item in bundle.files
                if item.role == "generated-report"
            }
            for other in inventory.bundles:
                if other.task_id == task_id:
                    continue
                if any(
                    item.role == "generated-report" and item.relative_path in report_paths
                    for item in other.files
                ):
                    raise ValueError("a generated report is shared with another task and was preserved")

            deletion_root = self.tasks_root / ".batman-deleted-tasks" / task_id
            if deletion_root.exists() or deletion_root.is_symlink():
                raise FileExistsError("a Deleted Items entry already exists for this task")
            moved = []
            manifest_files = []
            try:
                for item in bundle.files:
                    namespace = "task-reports" if item.role == "generated-report" else "task-workspace"
                    root = roots[namespace]
                    relative = _safe_relative(item.relative_path)
                    source = _safe_file(root, relative)
                    quarantine = root / ".batman-deleted-tasks" / task_id / namespace / relative
                    _ensure_safe_dirs(root, quarantine.relative_to(root).parent)
                    if quarantine.exists() or quarantine.is_symlink():
                        raise FileExistsError("quarantine destination already exists")
                    os.replace(source, quarantine)
                    moved.append((root, source, quarantine))
                    manifest_files.append({
                        "storage_root": namespace,
                        "original_path": relative.as_posix(),
                        "quarantine_path": quarantine.relative_to(root).as_posix(),
                        "size_bytes": item.size_bytes,
                        "role": item.role,
                    })

                manifest = {
                    "format": "batman-task-deleted-items-v1",
                    "task_id": task_id,
                    "title": bundle.title,
                    "assistant": bundle.assistant,
                    "status": bundle.status,
                    "deleted_at": time.time(),
                    "files": manifest_files,
                    "restore_supported": True,
                }
                deletion_root.mkdir(parents=True, exist_ok=True)
                manifest_path = deletion_root / "manifest.json"
                with manifest_path.open("x", encoding="utf-8") as stream:
                    json.dump(manifest, stream, ensure_ascii=False, indent=2)
                    stream.flush()
                    os.fsync(stream.fileno())

                if guard is not None:
                    _, store = guard
                    store._tasks.pop(task_id, None)
                return deletion_root
            except Exception:
                for root, source, quarantine in reversed(moved):
                    try:
                        _ensure_safe_dirs(root, source.relative_to(root).parent)
                        if quarantine.exists() and not source.exists():
                            os.replace(quarantine, source)
                    except OSError:
                        pass
                shutil.rmtree(deletion_root, ignore_errors=True)
                shutil.rmtree(
                    self.reports_root / ".batman-deleted-tasks" / task_id,
                    ignore_errors=True,
                )
                raise
        finally:
            self._release_guard(guard)

    def list_deleted(self) -> tuple[dict, ...]:
        root = self.tasks_root / ".batman-deleted-tasks"
        if root.is_symlink():
            raise OSError("Deleted Items root is a symbolic link")
        if not root.exists():
            return ()
        _safe_root(root)
        entries = []
        for entry_dir in sorted(root.iterdir()):
            try:
                entry_info = entry_dir.lstat()
                if stat.S_ISLNK(entry_info.st_mode) or not stat.S_ISDIR(entry_info.st_mode):
                    continue
                manifest_path = entry_dir / "manifest.json"
                info = manifest_path.lstat()
                if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                    continue
                item = json.loads(manifest_path.read_text(encoding="utf-8"))
                if (
                    isinstance(item, dict)
                    and item.get("format") == "batman-task-deleted-items-v1"
                    and item.get("task_id") == entry_dir.name
                    and isinstance(item.get("files"), list)
                ):
                    entries.append(item)
            except (OSError, ValueError, UnicodeError):
                continue
        return tuple(sorted(entries, key=lambda item: item.get("deleted_at", 0), reverse=True))

    def restore(self, task_id: str, *, confirmed: bool = False) -> Path:
        if confirmed is not True:
            raise PermissionError("explicit user confirmation is required to restore")
        task_id = _safe_task_id(task_id)
        if task_id is None:
            raise ValueError("invalid task ID")
        guard = self._engine_guard(task_id)
        manifest_relative = Path(".batman-deleted-tasks") / task_id / "manifest.json"
        moved = []
        try:
            manifest_path = _safe_file(self.tasks_root, manifest_relative)
            info = manifest_path.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise OSError("Deleted Items manifest is not a safe regular file")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if (
                not isinstance(manifest, dict)
                or manifest.get("format") != "batman-task-deleted-items-v1"
                or manifest.get("task_id") != task_id
                or not isinstance(manifest.get("files"), list)
            ):
                raise ValueError("invalid Deleted Items manifest")

            roots = {"task-workspace": self.tasks_root, "task-reports": self.reports_root}
            _safe_root(self.tasks_root)
            for item in manifest.get("files", []):
                if not isinstance(item, dict):
                    raise ValueError("invalid Deleted Items manifest entry")
                namespace = item.get("storage_root")
                if namespace not in roots:
                    raise ValueError("unknown storage root in Deleted Items manifest")
                root = roots[namespace]
                _safe_root(root)
                original = _safe_relative(item["original_path"])
                quarantine_relative = _safe_relative(item["quarantine_path"], allow_quarantine=True)
                role = item.get("role")
                if role not in {"task-record", "checkpoint", "work-file", "generated-report"}:
                    raise ValueError("unknown task artifact role in Deleted Items manifest")
                expected_namespace = "task-reports" if role == "generated-report" else "task-workspace"
                if namespace != expected_namespace:
                    raise ValueError("Deleted Items manifest role/root mismatch")
                if role == "task-record" and original.as_posix() != f"{task_id}.json":
                    raise ValueError("Deleted Items task-record path mismatch")
                if role == "checkpoint" and not (
                    original.name == f"{task_id}.turns.json"
                    or (original.name.startswith(f"{task_id}.") and original.name.endswith(".turns.json"))
                ):
                    raise ValueError("Deleted Items checkpoint path mismatch")
                if role == "work-file" and (not original.parts or original.parts[0] != task_id):
                    raise ValueError("Deleted Items work-file path mismatch")
                if role == "generated-report" and not original.parts:
                    raise ValueError("Deleted Items report path is invalid")
                expected_quarantine = Path(".batman-deleted-tasks") / task_id / namespace / original
                if quarantine_relative != expected_quarantine:
                    raise ValueError("Deleted Items quarantine path mismatch")
                source = _safe_file(root, quarantine_relative)
                destination = root / original
                if destination.exists() or destination.is_symlink():
                    raise FileExistsError(f"restore would overwrite existing file: {original}")
                _ensure_safe_dirs(root, original.parent)
                os.replace(source, destination)
                moved.append((root, source, destination))
            shutil.rmtree(self.tasks_root / ".batman-deleted-tasks" / task_id, ignore_errors=True)
            report_quarantine = self.reports_root / ".batman-deleted-tasks" / task_id
            shutil.rmtree(report_quarantine, ignore_errors=True)
            if guard is not None:
                _, store = guard
                restored = json.loads((self.tasks_root / f"{task_id}.json").read_text(encoding="utf-8"))
                if isinstance(restored, dict) and restored.get("id") == task_id:
                    store._tasks[task_id] = restored
            return self.tasks_root
        except Exception:
            for root, source, destination in reversed(moved):
                try:
                    _ensure_safe_dirs(root, source.relative_to(root).parent)
                    if destination.exists() and not source.exists():
                        os.replace(destination, source)
                except OSError:
                    pass
            raise
        finally:
            self._release_guard(guard)
