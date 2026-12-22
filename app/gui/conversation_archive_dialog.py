"""Search, restore, export and permanently delete archived conversations."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)


class ConversationArchiveDialog(QDialog):
    def __init__(self, archive_store, registry, open_session, *, parent=None):
        super().__init__(parent)
        self._archive_store = archive_store
        self._registry = registry
        self._open_session = open_session
        self._entries = {}
        self.setWindowTitle("BATMAN — Deleted Conversations Archive")
        self.setMinimumSize(560, 420)
        self.resize(680, 520)

        layout = QVBoxLayout(self)
        description = QLabel(
            "Archived copies are separate from active conversations and assistant memory. "
            "Restoring keeps the archive copy until you explicitly delete it."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        self._search = QLineEdit()
        self._search.setAccessibleName("Search deleted conversation archive")
        self._search.setPlaceholderText("Search archived titles and messages…")
        self._search.textChanged.connect(self.refresh)
        layout.addWidget(self._search)

        self._status = QLabel()
        self._status.setAccessibleName("Archive status")
        layout.addWidget(self._status)

        self._list = QListWidget()
        self._list.setAccessibleName("Archived conversations")
        self._list.itemDoubleClicked.connect(self._restore_selected)
        layout.addWidget(self._list, 1)

        actions = QHBoxLayout()
        self._restore = QPushButton("RESTORE")
        self._restore.clicked.connect(self._restore_selected)
        actions.addWidget(self._restore)
        self._export = QPushButton("EXPORT")
        self._export.clicked.connect(self._export_selected)
        actions.addWidget(self._export)
        self._delete = QPushButton("DELETE PERMANENTLY")
        self._delete.clicked.connect(self._delete_selected)
        actions.addWidget(self._delete)
        self._close = QPushButton("CLOSE")
        self._close.clicked.connect(self.accept)
        actions.addWidget(self._close)
        layout.addLayout(actions)

        self._list.currentItemChanged.connect(lambda *_: self._sync_actions())
        self.refresh()

    def refresh(self, *_):
        self._list.clear()
        self._entries.clear()
        query = self._search.text().strip()
        try:
            entries = self._archive_store.search(query)
        except (OSError, ValueError) as exc:
            self._status.setText("Archive could not be read: " + str(exc))
            self._sync_actions()
            return
        for entry in entries:
            session = entry.session
            archived = datetime.fromtimestamp(entry.archived_at).astimezone().strftime(
                "%Y-%m-%d %H:%M"
            )
            item = QListWidgetItem(
                f"{session.title}  ·  {entry.assistant_name or session.profile_id}  ·  "
                f"{len(session.messages)} messages  ·  archived {archived}"
            )
            key = str(entry.path)
            item.setData(Qt.ItemDataRole.UserRole, key)
            self._entries[key] = entry
            self._list.addItem(item)
        self._status.setText(f"{len(entries)} archived conversations")
        self._sync_actions()

    def _selected_entry(self):
        item = self._list.currentItem()
        if item is None:
            return None
        return self._entries.get(item.data(Qt.ItemDataRole.UserRole))

    def _sync_actions(self):
        enabled = self._selected_entry() is not None
        self._restore.setEnabled(enabled)
        self._export.setEnabled(enabled)
        self._delete.setEnabled(enabled)

    def _restore_selected(self, *_):
        entry = self._selected_entry()
        if entry is None:
            return
        try:
            restored = self._registry.restore_archived(entry.session)
        except (KeyError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Restore failed", str(exc))
            return
        self._open_session(restored)
        self._status.setText("Conversation restored. The archive copy was retained.")
        self.refresh()

    def _export_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        safe_title = "".join(
            char if char.isalnum() or char in "-_" else "-"
            for char in entry.session.title
        ).strip("-_") or "conversation"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export archived conversation", safe_title + ".md", "Markdown (*.md)"
        )
        if not path:
            return
        try:
            Path(path).write_text(
                self._archive_store.to_markdown(entry), encoding="utf-8", newline="\n"
            )
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        QMessageBox.information(self, "Archive exported", "The archived conversation was exported.")

    def _delete_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        answer = QMessageBox.question(
            self,
            "Permanently delete archive copy",
            "Permanently delete this archived copy? The active conversation, if restored, "
            "will not be affected.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self._archive_store.delete(
                entry.session.session_id,
                entry.session.profile_id,
                confirmed=True,
            )
        except (OSError, ValueError, PermissionError) as exc:
            QMessageBox.warning(self, "Archive deletion failed", str(exc))
            return
        self.refresh()
