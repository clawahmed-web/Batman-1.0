"""Read-only inventory of desktop background-task bundles.

A bundle groups a task JSON record, matching turn checkpoints, its work
directory, and its generated report (when the report is safely contained by the
configured reports root). This module never deletes, moves, rewrites or exports
files. Symlinks and unsafe paths are reported as review issues, not followed.
"""
from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path


_ACTIVE_STATUSES = {"queued", "scheduled", "running", "waiting_quota"}
_TERMINAL_STATUSES = {"done", "failed", "cancelled"}


@dataclass(frozen=True)
class TaskBundleFile:
    relative_path: str
    size_bytes: int
    role: str


@dataclass(frozen=True)
class TaskBundle:
    task_id: str
    title: str
    assistant: str
    status: str
    created_at: float
    finished_at: float
    measured_bytes: int
    file_count: int
    files: tuple[TaskBundleFile, ...]
    active: bool
    review_required: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class TaskBundleInventory:
    bundles: tuple[TaskBundle, ...]
    measured_bytes: int
    file_count: int
    complete: bool
    issues: tuple[str, ...]


def _safe_task_id(value: object) -> str | None:
    if not isinstance(value, str) or not value or value in {".", ".."}:
        return None
    if any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in value):
        return None
    return value


def _inside(root: Path, candidate: Path) -> bool:
    try:
        candidate.relative_to(root)
        return True
    except ValueError:
        return False


def _validate_directory_path(path: Path) -> bool:
    """Reject symlinks in existing path components; return False if missing."""
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            return False
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("directory path contains an unsafe component")
    return True


def _regular_file(path: Path) -> os.stat_result:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise OSError("not a regular non-symlink file")
    return info


def _scan_tree(root: Path, directory: Path, prefix: str, role: str,
               files: list[TaskBundleFile], issues: list[str]) -> None:
    """Walk without following links; unsafe descendants make the bundle reviewable."""
    try:
        info = directory.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            issues.append(f"{prefix}: unsafe directory")
            return
        children = sorted(directory.iterdir(), key=lambda p: p.name.casefold())
    except FileNotFoundError:
        return
    except OSError:
        issues.append(f"{prefix}: directory could not be inspected")
        return

    for child in children:
        relative = (Path(prefix) / child.name).as_posix()
        try:
            child_info = child.lstat()
            if stat.S_ISLNK(child_info.st_mode):
                issues.append(f"{relative}: symbolic link not followed")
            elif stat.S_ISDIR(child_info.st_mode):
                _scan_tree(root, child, relative, role, files, issues)
            elif stat.S_ISREG(child_info.st_mode):
                files.append(TaskBundleFile(relative, max(0, child_info.st_size), role))
            else:
                issues.append(f"{relative}: unsupported filesystem entry")
        except OSError:
            issues.append(f"{relative}: could not be inspected")


class TaskBundleReviewService:
    """Build a stable, read-only per-task view of desktop task persistence."""

    def __init__(self, tasks_root: str | os.PathLike[str],
                 reports_root: str | os.PathLike[str]) -> None:
        self.tasks_root = Path(os.path.abspath(Path(tasks_root).expanduser()))
        self.reports_root = Path(os.path.abspath(Path(reports_root).expanduser()))

    def scan(self) -> TaskBundleInventory:
        bundles: list[TaskBundle] = []
        global_issues: list[str] = []
        try:
            if not _validate_directory_path(self.tasks_root):
                return TaskBundleInventory((), 0, 0, True, ())
            task_paths = sorted(self.tasks_root.glob("*.json"), key=lambda p: p.name.casefold())
        except FileNotFoundError:
            return TaskBundleInventory((), 0, 0, True, ())
        except OSError:
            return TaskBundleInventory((), 0, 0, False, ("Task workspace unavailable or unsafe",))

        report_root_safe = False
        try:
            report_root_safe = _validate_directory_path(self.reports_root)
        except FileNotFoundError:
            report_root_safe = True  # no reports directory yet
        except OSError:
            global_issues.append("Reports root could not be inspected")

        for task_path in task_paths:
            if task_path.name.endswith(".turns.json"):
                continue
            try:
                _regular_file(task_path)
                raw = json.loads(task_path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    continue
            except (OSError, ValueError, UnicodeError):
                global_issues.append(f"{task_path.name}: task record could not be read")
                continue

            task_id = _safe_task_id(raw.get("id"))
            if task_id is None or task_path.name != f"{task_id}.json":
                global_issues.append(f"{task_path.name}: task ID does not match its safe filename")
                continue

            issues: list[str] = []
            files: list[TaskBundleFile] = []
            try:
                info = _regular_file(task_path)
                files.append(TaskBundleFile(task_path.name, max(0, info.st_size), "task-record"))
            except OSError:
                issues.append("Task record is not a safe regular file")

            for checkpoint in sorted(self.tasks_root.glob(f"{task_id}*.turns.json")):
                try:
                    if checkpoint.name not in {f"{task_id}.turns.json"} and not checkpoint.name.startswith(f"{task_id}."):
                        continue
                    info = _regular_file(checkpoint)
                    files.append(TaskBundleFile(checkpoint.name, max(0, info.st_size), "checkpoint"))
                except OSError:
                    issues.append(f"{checkpoint.name}: checkpoint is not a safe regular file")

            workdir = self.tasks_root / task_id
            if workdir.exists() or workdir.is_symlink():
                _scan_tree(self.tasks_root, workdir, task_id, "work-file", files, issues)

            report_value = raw.get("report")
            if report_value:
                try:
                    report_path = Path(str(report_value))
                    if not report_path.is_absolute():
                        report_path = self.reports_root / report_path
                    report_absolute = Path(os.path.abspath(report_path))
                    reports_absolute = Path(os.path.abspath(self.reports_root))
                    if not report_root_safe or not _inside(reports_absolute, report_absolute):
                        issues.append("Report path is outside the configured reports root")
                    else:
                        try:
                            relative_report = report_absolute.relative_to(reports_absolute)
                            current = reports_absolute
                            for part in relative_report.parts[:-1]:
                                current = current / part
                                part_info = current.lstat()
                                if stat.S_ISLNK(part_info.st_mode) or not stat.S_ISDIR(part_info.st_mode):
                                    raise OSError("report path contains an unsafe directory")
                            info = _regular_file(report_absolute)
                            files.append(TaskBundleFile(
                                relative_report.as_posix(),
                                max(0, info.st_size), "generated-report",
                            ))
                        except FileNotFoundError:
                            issues.append("Referenced report is missing")
                        except OSError:
                            issues.append("Referenced report is not a safe regular file")
                except (OSError, ValueError):
                    issues.append("Referenced report path is invalid")

            status = str(raw.get("status") or "unknown")
            active = status in _ACTIVE_STATUSES
            bundles.append(TaskBundle(
                task_id=task_id,
                title=str(raw.get("title") or raw.get("task") or task_id)[:160],
                assistant=str(raw.get("agent") or raw.get("profile_id") or "Unknown")[:100],
                status=status,
                created_at=float(raw.get("created") or 0),
                finished_at=float(raw.get("finished") or 0),
                measured_bytes=sum(item.size_bytes for item in files),
                file_count=len(files),
                files=tuple(files),
                active=active,
                review_required=bool(issues),
                issues=tuple(issues),
            ))

        bundles.sort(key=lambda item: (item.created_at, item.task_id), reverse=True)
        complete = not global_issues and all(not bundle.review_required for bundle in bundles)
        return TaskBundleInventory(
            bundles=tuple(bundles),
            measured_bytes=sum(bundle.measured_bytes for bundle in bundles),
            file_count=sum(bundle.file_count for bundle in bundles),
            complete=complete,
            issues=tuple(global_issues),
        )
