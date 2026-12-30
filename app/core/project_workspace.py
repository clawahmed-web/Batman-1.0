"""A workspace per project: its own folder, its own conversations, its own files.

The matrix asks for an independent project workspace. What makes it worth having is that
two projects do not bleed into each other: a file from one never shows up under the other,
and closing a project does not throw away what is in it.

The rules:

* a project has a folder of its own, and two projects cannot share one - a nested folder
  counts as sharing, in either direction;
* a file is only ever added by a path inside the project's own folder, so a crafted path
  cannot pull another project's file in or push one out;
* the conversations and tasks a project owns are listed on the project, not guessed from
  the folder;
* closing a project moves its folder into ``old/`` and keeps the record, so it can be
  opened again; nothing is deleted;
* an archived project still lists its files, and cannot be added to until it is reopened.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

REGISTRY_NAME = "projects.json"
OLD_DIR_NAME = "old"
_SLUG = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")


class ProjectError(RuntimeError):
    """The workspace cannot be created or used as asked."""


def _resolved(path) -> Path:
    return Path(os.path.realpath(path))


def _overlaps(first: Path, second: Path) -> bool:
    first, second = _resolved(first), _resolved(second)
    return first == second or first in second.parents or second in first.parents


@dataclass
class Project:
    """One project: where it lives and what belongs to it."""

    id: str
    name: str
    root: str
    conversations: list = field(default_factory=list)
    tasks: list = field(default_factory=list)
    notes: str = ""
    archived: bool = False
    created_at: str = ""

    def __post_init__(self):
        if not isinstance(self.id, str) or not _SLUG.fullmatch(self.id):
            raise ProjectError("a project id is short lower-case letters, digits, - or _")
        if not str(self.name or "").strip():
            raise ProjectError("a project needs a name")
        if not str(self.root or "").strip():
            raise ProjectError("a project needs a folder")
        self.conversations = [str(item) for item in (self.conversations or [])]
        self.tasks = [str(item) for item in (self.tasks or [])]


class Workspaces:
    """Every project, kept in one registry beside their folders."""

    def __init__(self, base):
        self.base = Path(base)
        self.base.mkdir(parents=True, exist_ok=True)

    # --- the registry -----------------------------------------------------

    def _registry(self) -> Path:
        return self.base / REGISTRY_NAME

    def _read(self) -> dict:
        path = self._registry()
        if not path.is_file():
            return {"projects": {}}
        try:
            body = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectError(f"the project registry cannot be read: {exc}") from exc
        if not isinstance(body, dict) or not isinstance(body.get("projects"), dict):
            raise ProjectError("the project registry is not shaped like a registry")
        return body

    def _write(self, body: dict) -> None:
        path = self._registry()
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
        os.replace(temporary, path)

    # --- projects ---------------------------------------------------------

    def create(self, project_id: str, name: str) -> Project:
        """Make a project and its folder. A folder that overlaps another is refused."""
        if not _SLUG.fullmatch(str(project_id or "")):
            raise ProjectError("a project id is short lower-case letters, digits, - or _")
        body = self._read()
        if project_id in body["projects"]:
            raise ProjectError(f"there is already a project called {project_id!r}")
        root = self.base / "projects" / project_id
        for existing in body["projects"].values():
            if _overlaps(root, Path(existing["root"])):
                raise ProjectError(
                    f"{project_id!r} would share a folder with {existing['id']!r}")
        root.mkdir(parents=True, exist_ok=True)
        project = Project(id=project_id, name=name, root=str(root),
                          created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        body["projects"][project_id] = asdict(project)
        self._write(body)
        return project

    def get(self, project_id: str) -> Project:
        body = self._read()
        entry = body["projects"].get(project_id)
        if entry is None:
            raise ProjectError(f"there is no project called {project_id!r}")
        return Project(**entry)

    def projects(self, include_archived: bool = False) -> list:
        body = self._read()
        items = [Project(**entry) for entry in body["projects"].values()]
        if not include_archived:
            items = [item for item in items if not item.archived]
        return sorted(items, key=lambda item: item.id)

    def _save(self, project: Project) -> None:
        body = self._read()
        if project.id not in body["projects"]:
            raise ProjectError(f"there is no project called {project.id!r}")
        body["projects"][project.id] = asdict(project)
        self._write(body)

    # --- what belongs to a project ---------------------------------------

    def add_conversation(self, project_id: str, conversation_id: str) -> Project:
        project = self._open(project_id)
        if conversation_id not in project.conversations:
            project.conversations.append(str(conversation_id))
            self._save(project)
        return project

    def add_task(self, project_id: str, task_id: str) -> Project:
        project = self._open(project_id)
        if task_id not in project.tasks:
            project.tasks.append(str(task_id))
            self._save(project)
        return project

    def _open(self, project_id: str) -> Project:
        project = self.get(project_id)
        if project.archived:
            raise ProjectError(f"{project_id!r} is closed; open it again before adding to it")
        return project

    def file_path(self, project_id: str, relative: str) -> Path:
        """A path inside the project's own folder, or a refusal."""
        project = self.get(project_id)
        root = _resolved(project.root)
        candidate = _resolved(root / str(relative))
        if candidate == root or root not in candidate.parents:
            raise ProjectError(f"{relative!r} is outside {project_id!r}")
        return candidate

    def add_file(self, project_id: str, relative: str, text: str) -> Path:
        """Write a file inside the project. Another project's folder is never touched."""
        self._open(project_id)
        path = self.file_path(project_id, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(text), encoding="utf-8")
        return path

    def files(self, project_id: str) -> list:
        """Every file in the project's folder, by path relative to it, sorted."""
        project = self.get(project_id)
        root = Path(project.root)
        if not root.is_dir():
            return []
        return sorted(path.relative_to(root).as_posix()
                      for path in root.rglob("*") if path.is_file())

    # --- closing and opening ---------------------------------------------

    def archive(self, project_id: str) -> Project:
        """Close a project: its folder moves into old/, and its record stays."""
        project = self.get(project_id)
        if project.archived:
            return project
        root = Path(project.root)
        if root.is_dir():
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            target = self.base / OLD_DIR_NAME / f"{project_id}-{stamp}"
            target.parent.mkdir(parents=True, exist_ok=True)
            suffix = 1
            while target.exists():
                suffix += 1
                target = target.with_name(f"{project_id}-{stamp}-{suffix}")
            shutil.move(str(root), str(target))
            project.root = str(target)
        project.archived = True
        self._save(project)
        return project

    def reopen(self, project_id: str) -> Project:
        """Open a closed project again, with everything it had."""
        project = self.get(project_id)
        if not project.archived:
            return project
        project.archived = False
        self._save(project)
        return project
