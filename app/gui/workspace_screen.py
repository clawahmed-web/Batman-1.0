"""What is in the workspace: the files the person dropped, listed with what is actually known.

`core.multimodal` could file an item with its measured size and digest and refuse to describe an image
it never looked at; nothing in the interface ever put anything in it. Ahmed's rule of 31 Dec makes that
a fault, so the drop zone now files what it is given and this screen shows the result: name, kind,
measured size, and a preview only where a preview is honest.

The screen never adds a description. An image shows its size and nothing else, which is the module's
rule and the reason it exists.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from core import multimodal, project_workspace
from core.i18n import current as ui_language
from core.i18n import t

# A dropped file is filed here. The cap is the module's own; this is only what the drop zone will
# read before it says it is too big, so a stray 4 GB video does not get copied first.
DROP_LIMIT = multimodal.MAX_BYTES

# The kind of a dropped file and the filing itself live in core.multimodal, so they can be tested on
# a machine with no Qt. This file draws the result.
kind_of = multimodal.kind_of
file_into_workspace = multimodal.file_into

from gui.bidi import align_text_box


class WorkspaceScreen(QDialog):
    """The items in the workspace, with search and a removal that keeps the file."""

    def __init__(self, *, workspace=None, projects=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        if ui_language() == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle(t("workspace.title"))
        self.setMinimumWidth(560)
        self._workspace = workspace if workspace is not None else multimodal.Workspace(
            Path("workspace"))
        self._projects = projects if projects is not None else project_workspace.Workspaces(
            Path("projects"))

        layout = QVBoxLayout(self)
        self._headline = QLabel("")
        self._headline.setWordWrap(True)
        layout.addWidget(self._headline)

        row = QHBoxLayout()
        self._query = QLineEdit()
        self._query.setPlaceholderText(t("workspace.search_hint"))
        self._search = QPushButton(t("workspace.search"))
        self._search.clicked.connect(self.search)
        self._remove = QPushButton(t("workspace.remove"))
        self._remove.clicked.connect(self.remove_selected)
        row.addWidget(self._query)
        row.addWidget(self._search)
        row.addWidget(self._remove)
        layout.addLayout(row)

        self._list = QListWidget()
        layout.addWidget(self._list, 1)

        self._detail = QPlainTextEdit()
        align_text_box(self._detail)
        self._detail.setReadOnly(True)
        if ui_language() == "ar":
            # A sentence that starts in Arabic and carries a path reads backwards in a
            # left-to-right text area, so the paragraph itself is set to Arabic.
            self._detail.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._detail.setFixedHeight(90)
        layout.addWidget(self._detail)

        # -- projects: one folder each, and closing one moves it into old/ ----
        projects_head = QLabel(t("workspace.projects_head"))
        projects_head.setWordWrap(True)
        layout.addWidget(projects_head)

        new_row = QHBoxLayout()
        self._project_name = QLineEdit()
        self._project_name.setPlaceholderText(t("workspace.project_name_hint"))
        self._project_name.setAccessibleName(t("workspace.project_name_accessible"))
        self._project_id = QLineEdit()
        self._project_id.setPlaceholderText(t("workspace.project_id_hint"))
        self._project_id.setAccessibleName(t("workspace.project_id_accessible"))
        self._project_new = QPushButton(t("workspace.new_project"))
        self._project_new.setAccessibleName(t("workspace.new_project_accessible"))
        self._project_new.clicked.connect(
            lambda: self.new_project(self._project_name.text(), self._project_id.text()))
        self._project_archive = QPushButton(t("workspace.close_project"))
        self._project_archive.setAccessibleName(t("workspace.close_project_accessible"))
        self._project_archive.setAccessibleDescription(t("workspace.close_project_description"))
        self._project_archive.clicked.connect(self.archive_selected_project)
        for widget in (self._project_name, self._project_id, self._project_new,
                       self._project_archive):
            new_row.addWidget(widget)
        layout.addLayout(new_row)

        self._project_list = QListWidget()
        self._project_list.setAccessibleName(t("workspace.projects_accessible"))
        self._project_list.setMaximumHeight(110)
        layout.addWidget(self._project_list)

        self._close = QPushButton(t("workspace.close"))
        self._close.clicked.connect(self.accept)
        layout.addWidget(self._close)

        self.refresh()
        self.refresh_projects()

    # -- projects ----------------------------------------------------------
    def refresh_projects(self) -> int:
        """Every project, open and closed, with where its folder is."""
        self._project_list.clear()
        try:
            rows = self._projects.projects(include_archived=True)
        except project_workspace.ProjectError as exc:
            self._detail.setPlainText(t("workspace.projects_unreadable", error=str(exc)))
            return 0
        for project in rows:
            state = (t("workspace.project_closed") if project.archived
                     else t("workspace.project_open"))
            self._project_list.addItem(f"{project.name} · {project.id} · {state}")
        return len(rows)

    def new_project(self, name: str, project_id: str) -> dict:
        """Make a project folder, or say why not. Nothing is created when the name is refused."""
        try:
            project = self._projects.create(str(project_id or "").strip(), str(name or "").strip())
        except project_workspace.ProjectError as exc:
            self._detail.setPlainText(t("workspace.not_created", error=str(exc)))
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._detail.setPlainText(t("workspace.not_created", error=str(exc)))
            return {"ok": False, "error": str(exc)}
        self._project_name.clear()
        self._project_id.clear()
        self.refresh_projects()
        self._detail.setPlainText(t("workspace.created", name=project.name, path=project.root))
        return {"ok": True, "id": project.id, "root": str(project.root)}

    def archive_selected_project(self) -> dict:
        """Close the selected project: its folder moves into old/, and it stays in the list."""
        item = self._project_list.currentItem()
        if item is None:
            self._detail.setPlainText(t("workspace.pick_project"))
            return {"ok": False, "error": "nothing selected"}
        parts = [part.strip() for part in item.text().split(" · ")]
        project_id = parts[1] if len(parts) > 1 else ""
        try:
            project = self._projects.archive(project_id)
        except project_workspace.ProjectError as exc:
            self._detail.setPlainText(t("workspace.not_closed", error=str(exc)))
            return {"ok": False, "error": str(exc)}
        self.refresh_projects()
        self._detail.setPlainText(t("workspace.closed", name=project.name, path=project.root))
        return {"ok": True, "id": project.id, "root": str(project.root)}

    # -- the list ----------------------------------------------------------
    def refresh(self, rows=None) -> int:
        rows = self._workspace.listing() if rows is None else rows
        self._list.clear()
        for row in rows:
            self._list.addItem(f"{row['name']} · {row['kind']} · "
                               f"{row['size_bytes'] / 1024:.1f} KB")
        self._headline.setText(t("workspace.empty") if not rows
                               else t("workspace.count", count=str(len(rows))))
        return len(rows)

    def search(self) -> int:
        query = self._query.text().strip()
        if not query:
            return self.refresh()
        hits = self._workspace.search(query)
        count = self.refresh([{"name": hit["name"], "kind": hit.get("kind", ""),
                               "size_bytes": hit.get("size_bytes", 0)} for hit in hits])
        self._detail.setPlainText("\n".join(
            f"{hit['name']}: {hit.get('matched', '')}" for hit in hits))
        return count

    def remove_selected(self) -> str:
        item = self._list.currentItem()
        if item is None:
            return ""
        name = item.text().split(" · ")[0]
        try:
            moved = self._workspace.remove(name)
        except multimodal.WorkspaceError as exc:
            self._detail.setPlainText(str(exc))
            return ""
        self.refresh()
        self._detail.setPlainText(t("workspace.moved", path=str(moved)))
        return str(moved)

    def headline(self) -> str:
        return self._headline.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
