"""Size-aware manual storage review; every deletion is explicitly selected."""
from __future__ import annotations

import json

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QVBoxLayout,
)

from core.assistant_session_store import AssistantSessionStore
from core.storage_quota import StorageQuotaManager


class StorageReviewDialog(QDialog):
    def __init__(
        self, registry, profiles, settings, archive_before_delete, can_delete,
        on_delete, *, parent=None
    ):
        super().__init__(parent)
        self._registry = registry
        self._profiles = profiles
        self._settings = settings
        self._archive_before_delete = archive_before_delete
        self._can_delete = can_delete
        self._on_delete = on_delete
        self._sessions = {}
        self._encoder = AssistantSessionStore(settings.conversation_root)
        self.setWindowTitle("BATMAN — Manage Storage")
        self.setMinimumSize(640, 480)
        self.resize(780, 600)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Select exactly which active conversations to remove. Sizes are estimates per "
            "conversation; the summary shows measured folder usage. Nothing is deleted until "
            "you choose an action and confirm it."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self._usage = QLabel()
        self._usage.setAccessibleName("Measured storage usage by category")
        self._usage.setWordWrap(True)
        layout.addWidget(self._usage)
        self._list = QListWidget()
        self._list.setAccessibleName("Select conversations for manual cleanup")
        self._list.itemChanged.connect(lambda *_: self._sync_actions())
        layout.addWidget(self._list, 1)

        actions = QHBoxLayout()
        self._archive_delete = QPushButton("ARCHIVE & DELETE SELECTED")
        self._archive_delete.clicked.connect(self._archive_delete_selected)
        actions.addWidget(self._archive_delete)
        self._delete_no_backup = QPushButton("DELETE SELECTED WITHOUT BACKUP")
        self._delete_no_backup.clicked.connect(self._delete_without_backup_selected)
        actions.addWidget(self._delete_no_backup)
        self._close = QPushButton("CLOSE")
        self._close.clicked.connect(self.accept)
        actions.addWidget(self._close)
        layout.addLayout(actions)
        self.refresh()

    def _estimated_size(self, session) -> int:
        row = self._encoder._encode(session, session.profile_id)
        return len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    def _refresh_usage(self) -> None:
        rows = []
        for label, root, quota in (
            ("Conversations", self._settings.conversation_root, self._settings.conversation_quota_bytes),
            ("Archive", self._settings.archive_root, self._settings.archive_quota_bytes),
            ("Backups", self._settings.backup_root, self._settings.backup_quota_bytes),
        ):
            if not root or quota is None:
                rows.append(label + ": not configured")
                continue
            try:
                usage = StorageQuotaManager(
                    root, quota, warning_ratio=self._settings.warning_ratio
                ).snapshot()
                rows.append(
                    f"{label}: {usage.used_bytes / (1024 ** 3):.2f} / "
                    f"{usage.quota_bytes / (1024 ** 3):.2f} GB"
                )
            except (OSError, ValueError):
                rows.append(label + ": usage unavailable")
        self._usage.setText("   |   ".join(rows))

    def refresh(self) -> None:
        self._list.clear()
        self._sessions.clear()
        decorated = []
        for profile_id in self._profiles:
            for session in self._registry.list_sessions(profile_id=profile_id):
                try:
                    size = self._estimated_size(session)
                except (TypeError, ValueError):
                    size = 0
                profile = self._profiles.get(session.profile_id)
                assistant_name = str(getattr(profile, "display_name", session.profile_id))
                decorated.append((size, assistant_name, session))
        decorated.sort(key=lambda row: (-row[0], row[2].created_at))
        for size, assistant_name, session in decorated:
            pinned = " · PINNED" if session.pinned else ""
            item = QListWidgetItem(
                f"{session.title} · {assistant_name} · "
                f"{size / (1024 ** 2):.2f} MB estimated{pinned}"
            )
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setData(Qt.ItemDataRole.UserRole, session.session_id)
            self._sessions[session.session_id] = session
            self._list.addItem(item)
        self._refresh_usage()
        self._sync_actions()

    def _selected(self):
        selected = []
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                session = self._sessions.get(item.data(Qt.ItemDataRole.UserRole))
                if session is not None:
                    selected.append(session)
        return selected

    def _sync_actions(self) -> None:
        enabled = bool(self._selected())
        self._archive_delete.setEnabled(enabled and self._archive_before_delete is not None)
        self._delete_no_backup.setEnabled(enabled)

    def _confirm(self, sessions, action: str) -> bool:
        pinned = sum(1 for session in sessions if session.pinned)
        detail = (
            f"{len(sessions)} conversation(s) selected for {action}. "
            "Pinned items are included only because you explicitly selected them."
        )
        if pinned:
            detail += f" This includes {pinned} pinned conversation(s)."
        return QMessageBox.question(
            self, "Confirm storage cleanup", detail,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes

    def _apply_delete(self, sessions, *, archive_first: bool) -> None:
        completed = 0
        skipped = []
        for session in sessions:
            if not self._can_delete(session):
                skipped.append(session.title + ": an assistant is still responding")
                continue
            if archive_first:
                try:
                    self._archive_before_delete(session)
                except Exception as exc:
                    skipped.append(session.title + ": archive failed — " + str(exc))
                    continue
            try:
                deleted = self._registry.delete(
                    session.session_id, profile_id=session.profile_id
                )
            except (KeyError, ValueError, RuntimeError) as exc:
                skipped.append(session.title + ": delete failed — " + str(exc))
                continue
            if deleted:
                self._on_delete(session.session_id)
                completed += 1
        message = f"Deleted {completed} conversation(s)."
        if skipped:
            message += "\n\nNot deleted:\n" + "\n".join(skipped)
        self.refresh()
        self._status_message(message)

    def _status_message(self, message: str) -> None:
        self._usage.setText(self._usage.text() + "\n" + message)

    def _archive_delete_selected(self) -> None:
        sessions = self._selected()
        if sessions and self._confirm(sessions, "archive and delete"):
            self._apply_delete(sessions, archive_first=True)

    def _delete_without_backup_selected(self) -> None:
        sessions = self._selected()
        if sessions and self._confirm(sessions, "permanently delete without an archive backup"):
            self._apply_delete(sessions, archive_first=False)
