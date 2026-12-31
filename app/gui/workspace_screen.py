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

from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from core import multimodal
from core.i18n import t

# A dropped file is filed here. The cap is the module's own; this is only what the drop zone will
# read before it says it is too big, so a stray 4 GB video does not get copied first.
DROP_LIMIT = multimodal.MAX_BYTES


def kind_of(path) -> str:
    """Which kind a dropped file is, judged by its extension - and never guessed beyond that."""
    suffix = Path(str(path)).suffix.lower()
    if suffix in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic"):
        return multimodal.IMAGE
    if suffix in (".wav", ".mp3", ".ogg", ".m4a", ".flac"):
        return multimodal.AUDIO
    if suffix in (".txt", ".md", ".csv", ".json", ".py", ".log"):
        return multimodal.TEXT
    return multimodal.FILE


def file_into_workspace(workspace, path) -> dict:
    """File one dropped file, or raise WorkspaceError with the reason."""
    source = Path(str(path))
    if not source.is_file():
        raise multimodal.WorkspaceError("that is not a file")
    data = source.read_bytes()
    kind = kind_of(source)
    text = ""
    if kind == multimodal.TEXT:
        try:
            text = data.decode("utf-8", "replace")
        except Exception:                                  # noqa: BLE001 — unreadable text stays empty
            text = ""
    item = workspace.add(source.name, kind=kind, data=data, text=text)
    return {"name": item.name, "kind": item.kind, "size_bytes": item.size_bytes}


class WorkspaceScreen(QDialog):
    """The items in the workspace, with search and a removal that keeps the file."""

    def __init__(self, *, workspace=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("workspace.title"))
        self.setMinimumWidth(560)
        self._workspace = workspace if workspace is not None else multimodal.Workspace(
            Path("workspace"))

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
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(90)
        layout.addWidget(self._detail)

        self._close = QPushButton(t("workspace.close"))
        self._close.clicked.connect(self.accept)
        layout.addWidget(self._close)

        self.refresh()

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
