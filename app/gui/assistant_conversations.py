"""Independent Qt windows for profile-scoped interactive conversations."""
from __future__ import annotations

import threading
from pathlib import Path
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QFileDialog, QListWidgetItem, QMessageBox, QPushButton, QPlainTextEdit, QVBoxLayout,
)

from gui.style import px_font
from gui.theme import C


class AssistantConversationWindow(QDialog):
    """One modeless chat window bound to exactly one session and profile."""

    _reply_ready = pyqtSignal(object)
    _reply_failed = pyqtSignal(str)

    def __init__(self, service, registry, session, profile_name: str, *, service_factory=None, parent=None):
        super().__init__(parent)
        self._service = service
        self._service_factory = service_factory
        self._registry = registry
        self._session = session
        self._profile_name = profile_name
        self._busy = False
        self._closing = False
        self._deleted = False
        self._signal_lock = threading.Lock()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setWindowTitle(f"{profile_name} — {session.title}")
        self.setMinimumSize(460, 420)
        self.resize(620, 520)

        layout = QVBoxLayout(self)
        self._heading = QLabel(f"{profile_name}  ·  {session.title}")
        heading = self._heading
        heading.setAccessibleName("Conversation heading")
        heading.setFont(px_font(12))
        heading.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        layout.addWidget(heading)

        self._transcript = QPlainTextEdit()
        self._transcript.setReadOnly(True)
        self._transcript.setAccessibleName(f"{profile_name} conversation transcript")
        self._transcript.setAccessibleDescription(
            "Messages belonging only to this assistant conversation."
        )
        self._transcript.setFont(px_font(11))
        self._transcript.setStyleSheet(
            f"QPlainTextEdit {{ color: {C.TEXT}; background: {C.BG}; "
            f"border: 1px solid {C.PRI_DIM}; border-radius: 5px; padding: 8px; }}"
        )
        layout.addWidget(self._transcript, 1)

        self._status = QLabel("Closed session — read only." if session.closed_at else "Ready")
        self._status.setAccessibleName("Conversation status")
        self._status.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        layout.addWidget(self._status)

        row = QHBoxLayout()
        self._input = QLineEdit()
        self._input.setAccessibleName(f"Message {profile_name}")
        self._input.setAccessibleDescription(
            "Enter a message for this conversation. Its history is isolated from other sessions."
        )
        self._input.setPlaceholderText("Write a message…")
        self._input.returnPressed.connect(self._send)
        row.addWidget(self._input, 1)
        self._send_button = QPushButton("SEND")
        self._send_button.setAccessibleName("Send conversation message")
        self._send_button.clicked.connect(self._send)
        row.addWidget(self._send_button)
        layout.addLayout(row)

        self._reply_ready.connect(self._on_reply)
        self._reply_failed.connect(self._on_failure)
        self._render_history()
        self._set_input_enabled(not bool(session.closed_at))

    def _render_history(self):
        self._transcript.clear()
        for message in self._session.messages:
            speaker = "YOU" if message.role == "user" else self._profile_name.upper()
            self._transcript.appendPlainText(f"{speaker}\n{message.content}\n")

    def _set_input_enabled(self, enabled: bool):
        self._input.setEnabled(enabled and not self._busy)
        self._send_button.setEnabled(enabled and not self._busy)

    def _send(self):
        if self._busy or self._closing:
            return
        try:
            self._session = self._registry.get(
                self._session.session_id, profile_id=self._session.profile_id
            )
        except (KeyError, ValueError):
            self._status.setText("This conversation was deleted. Create a new session to continue.")
            self._set_input_enabled(False)
            return
        if self._session.closed_at:
            self._status.setText("This session has ended and is read only.")
            self._set_input_enabled(False)
            return
        text = self._input.text().strip()
        if not text:
            return
        if self._service is None:
            try:
                if self._service_factory is None:
                    raise RuntimeError("No text provider is configured")
                self._service = self._service_factory()
            except Exception as exc:
                QMessageBox.warning(
                    self, "Text provider unavailable",
                    f"Cannot send this message ({type(exc).__name__}). "
                    "Configure a text LLM provider in Engine & Providers.",
                )
                return
        self._input.clear()
        self._busy = True
        self._set_input_enabled(True)
        self._status.setText("Waiting for assistant response…")
        self._worker_text = text
        threading.Thread(target=self._run_request, args=(self._session.session_id, self._session.profile_id, text), daemon=True,
                         name=f"batman-chat-{self._session.session_id[:8]}").start()

    def _run_request(self, session_id: str, profile_id: str, text: str):
        try:
            session = self._service.respond(session_id, profile_id, text)
            with self._signal_lock:
                if not self._closing:
                    self._reply_ready.emit(session)
        except Exception as exc:
            with self._signal_lock:
                if not self._closing:
                    self._reply_failed.emit(type(exc).__name__)

    def prepare_close(self):
        """Prevent worker callbacks from targeting this dialog during teardown."""
        with self._signal_lock:
            self._closing = True

    def purge(self):
        """Clear visible session data and suppress any in-flight worker callback."""
        self.prepare_close()
        self._deleted = True
        self._session = None
        self._transcript.clear()
        self._status.setText("Conversation deleted.")
        self._set_input_enabled(False)

    def _on_reply(self, session):
        if self._deleted:
            return
        self._session = session
        self._busy = False
        self.setWindowTitle(f"{self._profile_name} — {session.title}")
        self._heading.setText(f"{self._profile_name}  ·  {session.title}")
        self._render_history()
        self._status.setText("Response received")
        self._set_input_enabled(not bool(session.closed_at))

    def _on_failure(self, error_type: str):
        if self._deleted:
            return
        self._busy = False
        try:
            self._session = self._registry.get(
                self._session.session_id, profile_id=self._session.profile_id
            )
        except (KeyError, ValueError):
            self._status.setText("This conversation was deleted. Its history is no longer available.")
            self._set_input_enabled(False)
            return
        if self._session.closed_at:
            self._status.setText("This session has ended. Its history is read only.")
            self._set_input_enabled(False)
            return
        self._input.setText(getattr(self, "_worker_text", ""))
        self._status.setText(
            f"Request failed ({error_type}). Message was not saved; you can retry."
        )
        self._set_input_enabled(True)
        self._input.setFocus()


class AssistantConversationHub(QDialog):
    """Session switcher; each Open action creates or focuses an isolated window."""

    def __init__(self, registry, profiles, open_session, *, on_delete=None, on_rename=None, on_clear=None, can_delete=None, on_storage_settings=None, storage_quota_manager=None, backup_quota_manager=None, archive_before_delete=None, on_open_archive=None, on_manage_storage=None, selected_profile=None, parent=None):
        super().__init__(parent)
        self._registry = registry
        self._profiles = profiles
        self._open_session = open_session
        self._on_delete = on_delete or (lambda _session_id: None)
        self._on_rename = on_rename or (lambda _session: None)
        self._on_clear = on_clear or (lambda _session: None)
        self._can_delete = can_delete or (lambda _session: True)
        self._on_storage_settings = on_storage_settings
        self._storage_quota_manager = storage_quota_manager
        self._backup_quota_manager = backup_quota_manager
        self._archive_before_delete = archive_before_delete
        self._on_open_archive = on_open_archive
        self._on_manage_storage = on_manage_storage
        self._storage_blocked = False
        self.setWindowTitle("BATMAN — Conversations")
        self.setMinimumSize(430, 360)
        self.resize(500, 440)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("ASSISTANT"))
        storage_note = QLabel(
            "Conversations are saved automatically on this device. They are not synced to the cloud. "
            "Nothing is deleted automatically. Open MANAGE STORAGE to choose what to remove."
        )
        storage_note.setAccessibleName("Local conversation storage information")
        storage_note.setWordWrap(True)
        storage_note.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        layout.addWidget(storage_note)
        self._profile = QComboBox()
        self._profile.setAccessibleName("Choose assistant for conversations")
        for profile in profiles.values():
            self._profile.addItem(profile.display_name, profile.id)
        if selected_profile:
            index = self._profile.findData(selected_profile)
            if index >= 0:
                self._profile.setCurrentIndex(index)
        self._profile.currentIndexChanged.connect(self.refresh)
        layout.addWidget(self._profile)

        self._search = QLineEdit()
        self._search.setAccessibleName("Search conversations")
        self._search.setPlaceholderText("Search this assistant's conversations…")
        self._search.textChanged.connect(self.refresh)
        layout.addWidget(self._search)

        self._capacity_status = QLabel()
        self._capacity_status.setAccessibleName("Conversation storage capacity")
        self._capacity_status.setAccessibleDescription(
            "Shows how many in-memory conversation sessions are in use and the configured limit."
        )
        layout.addWidget(self._capacity_status)

        self._storage_status = QLabel()
        self._storage_status.setAccessibleName("Library storage usage and quota")
        self._storage_status.setWordWrap(True)
        layout.addWidget(self._storage_status)

        self._list = QListWidget()
        self._list.setAccessibleName("Saved conversations")
        self._list.setAccessibleDescription(
            "Locally saved sessions are listed only for the selected assistant profile."
        )
        self._list.itemDoubleClicked.connect(self._open_selected)
        self._list.currentItemChanged.connect(lambda *_: self._sync_pin_button())
        layout.addWidget(self._list, 1)

        buttons = QHBoxLayout()
        self._new = QPushButton("NEW")
        self._new.setAccessibleName("Create a new conversation")
        self._new.clicked.connect(self._create)
        buttons.addWidget(self._new)
        self._open = QPushButton("OPEN")
        self._open.clicked.connect(self._open_selected)
        buttons.addWidget(self._open)
        self._close = QPushButton("END SESSION")
        self._close.clicked.connect(self._end_selected)
        buttons.addWidget(self._close)
        self._rename = QPushButton("RENAME")
        self._rename.setAccessibleName("Rename selected conversation")
        self._rename.clicked.connect(self._rename_selected)
        buttons.addWidget(self._rename)
        self._pin = QPushButton("PIN")
        self._pin.setAccessibleName("Pin selected conversation")
        self._pin.clicked.connect(self._toggle_pin_selected)
        buttons.addWidget(self._pin)
        self._export = QPushButton("EXPORT")
        self._export.setAccessibleName("Export selected conversation")
        self._export.clicked.connect(self._export_selected)
        buttons.addWidget(self._export)
        storage_buttons = QHBoxLayout()
        self._storage_settings = QPushButton("STORAGE SETTINGS")
        self._storage_settings.setAccessibleName("Open Library storage settings")
        self._storage_settings.clicked.connect(self._open_storage_settings)
        self._storage_settings.setEnabled(self._on_storage_settings is not None)
        storage_buttons.addWidget(self._storage_settings)
        self._archive_button = QPushButton("ARCHIVE")
        self._archive_button.setAccessibleName("Open deleted conversations archive")
        self._archive_button.clicked.connect(self._open_archive)
        self._archive_button.setEnabled(self._on_open_archive is not None)
        storage_buttons.addWidget(self._archive_button)
        self._manage_storage = QPushButton("MANAGE STORAGE")
        self._manage_storage.setAccessibleName("Review and manually clean up Library storage")
        self._manage_storage.clicked.connect(self._manage_storage_clicked)
        self._manage_storage.setEnabled(self._on_manage_storage is not None)
        storage_buttons.addWidget(self._manage_storage)
        self._clear_history = QPushButton("CLEAR HISTORY")
        self._clear_history.setAccessibleName("Clear selected conversation history")
        self._clear_history.clicked.connect(self._clear_selected_history)
        buttons.addWidget(self._clear_history)
        self._delete = QPushButton("DELETE")
        self._delete.clicked.connect(self._delete_selected)
        buttons.addWidget(self._delete)
        layout.addLayout(buttons)
        layout.addLayout(storage_buttons)
        self.refresh()

    def _profile_id(self):
        return self._profile.currentData()

    def _manage_storage_clicked(self):
        if self._on_manage_storage is not None:
            self._on_manage_storage()

    def _open_archive(self):
        if self._on_open_archive is not None:
            self._on_open_archive()

    def _refresh_storage_status(self):
        managers = (
            ("Conversations", self._storage_quota_manager, True),
            ("Recovery backups", self._backup_quota_manager, True),
        )
        rows = []
        blocked = False
        for label, manager, required_for_new in managers:
            if manager is None:
                continue
            try:
                usage = manager.snapshot()
            except (OSError, ValueError, RuntimeError):
                rows.append(label + ": usage unavailable — new conversations paused")
                if required_for_new:
                    blocked = True
                continue
            used_gb = usage.used_bytes / (1024 ** 3)
            quota_gb = usage.quota_bytes / (1024 ** 3)
            remaining_gb = usage.remaining_bytes / (1024 ** 3)
            state = " · WARNING" if usage.warning else ""
            if usage.full:
                state = " · FULL"
                if required_for_new:
                    blocked = True
            rows.append(
                f"{label}: {used_gb:.2f} / {quota_gb:.2f} GB · "
                f"{remaining_gb:.2f} GB remaining{state}"
            )
        if not rows:
            rows.append("Library quota is not configured.")
        status = "\\n".join(rows)
        if blocked:
            status += "\\nNew conversations are paused. Open MANAGE STORAGE to choose what to remove; nothing is deleted automatically."
        self._storage_status.setText(status)
        self._storage_blocked = blocked

    def _open_storage_settings(self):
        if self._on_storage_settings is not None:
            self._on_storage_settings()

    def refresh(self, *_):
        self._list.clear()
        profile_id = self._profile_id()
        if not profile_id:
            return
        query = self._search.text().strip().casefold()
        sessions = self._registry.list_sessions(profile_id=profile_id)
        self._capacity_status.setText(
            f"{len(sessions)} for this assistant · "
            f"{self._registry.total_sessions}/{self._registry.capacity} total sessions"
        )
        self._refresh_storage_status()
        self._new.setEnabled(
            self._registry.total_sessions < self._registry.capacity
            and not self._storage_blocked
        )
        for session in sessions:
            if query and query not in session.title.casefold():
                continue
            state = " · CLOSED" if session.closed_at else ""
            pin_mark = "★ " if session.pinned else ""
            item = QListWidgetItem(
                f"{pin_mark}{session.title}  ·  {len(session.messages)} messages{state}"
            )
            item.setData(Qt.ItemDataRole.UserRole, session.session_id)
            item.setToolTip(
                f"Created {datetime.fromtimestamp(session.created_at).strftime('%Y-%m-%d %H:%M')}"
            )
            self._list.addItem(item)
        self._sync_pin_button()

    def _sync_pin_button(self):
        session = self._selected_session()
        pinned = bool(session and session.pinned)
        self._pin.setText("UNPIN" if pinned else "PIN")
        self._pin.setAccessibleName(
            "Unpin selected conversation" if pinned else "Pin selected conversation"
        )
        self._pin.setEnabled(session is not None)
        if hasattr(self, "_clear_history"):
            self._clear_history.setEnabled(bool(session and session.messages))

    def _toggle_pin_selected(self):
        session = self._selected_session()
        if session is None:
            return
        try:
            updated = self._registry.set_pinned(
                session.session_id, profile_id=session.profile_id, pinned=not session.pinned
            )
        except (KeyError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Pin change failed", str(exc))
            self.refresh()
            return
        self.refresh()
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == updated.session_id:
                self._list.setCurrentItem(item)
                break

    def _selected_session(self):
        item = self._list.currentItem()
        if item is None:
            return None
        try:
            return self._registry.get(
                item.data(Qt.ItemDataRole.UserRole), profile_id=self._profile_id()
            )
        except (KeyError, ValueError):
            self.refresh()
            return None

    def _create(self):
        try:
            session = self._registry.create(self._profile_id())
        except (KeyError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(
                self, "Cannot create conversation",
                f"A new session could not be created ({type(exc).__name__}). "
                "Check available storage space, folder permissions and session capacity.",
            )
            self.refresh()
            return
        self._open_session(session)
        self.refresh()

    def _open_selected(self, *_):
        session = self._selected_session()
        if session is not None:
            self._open_session(session)

    def _rename_selected(self):
        session = self._selected_session()
        if session is None:
            return
        title, accepted = QInputDialog.getText(
            self, "Rename conversation", "Conversation name:", text=session.title
        )
        if not accepted:
            return
        try:
            renamed = self._registry.rename(
                session.session_id, profile_id=session.profile_id, title=title
            )
        except (KeyError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Rename failed", str(exc))
            return
        self._on_rename(renamed)
        self.refresh()
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == session.session_id:
                self._list.setCurrentItem(item)
                break

    def _end_selected(self):
        session = self._selected_session()
        if session is None or session.closed_at:
            return
        try:
            self._registry.close(session.session_id, profile_id=session.profile_id)
        except (KeyError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Cannot end conversation", str(exc))
        self.refresh()

    def _clear_selected_history(self):
        session = self._selected_session()
        if session is None or not session.messages:
            return
        if not self._can_delete(session):
            return
        prompt = QMessageBox(self)
        prompt.setWindowTitle("Clear conversation history")
        prompt.setText(
            "Archive a verified copy of this conversation before clearing its messages?"
        )
        archive_button = prompt.addButton(
            "Archive then clear", QMessageBox.ButtonRole.AcceptRole
        )
        clear_button = prompt.addButton(
            "Clear without archive", QMessageBox.ButtonRole.DestructiveRole
        )
        prompt.addButton(QMessageBox.StandardButton.Cancel)
        prompt.setDefaultButton(archive_button)
        prompt.exec()
        choice = prompt.clickedButton()
        if choice not in (archive_button, clear_button):
            return
        if choice is archive_button:
            try:
                if self._archive_before_delete is None:
                    raise RuntimeError("Conversation archive is not configured")
                self._archive_before_delete(session)
            except Exception as exc:
                answer = QMessageBox.question(
                    self,
                    "Archive failed",
                    "The archive copy could not be verified. The current history is intact. "
                    "Do you explicitly want to clear it without a backup?\n\n" + str(exc),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
        try:
            updated = self._on_clear(session)
        except (RuntimeError, KeyError, ValueError) as exc:
            QMessageBox.warning(self, "Cannot clear history", str(exc))
            return
        self.refresh()
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == updated.session_id:
                self._list.setCurrentItem(item)
                break

    def _export_selected(self):
        """Export one explicitly selected session to a user-chosen local file."""
        session = self._selected_session()
        if session is None:
            return
        safe_title = "".join(
            char if char.isalnum() or char in "-_" else "-"
            for char in session.title
        ).strip("-_") or "conversation"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export conversation",
            f"{safe_title}.md",
            "Markdown (*.md)",
        )
        if not path:
            return
        try:
            lines = [
                f"# {session.title}",
                "",
                f"- Assistant profile: {session.profile_id}",
                f"- Created: {datetime.fromtimestamp(session.created_at).astimezone().isoformat()}",
                f"- Updated: {datetime.fromtimestamp(session.updated_at).astimezone().isoformat()}",
                f"- Status: {'Closed' if session.closed_at else 'Open'}",
                f"- Pinned: {'Yes' if session.pinned else 'No'}",
                "",
            ]
            for message in session.messages:
                speaker = "You" if message.role == "user" else "Assistant"
                lines.extend((f"## {speaker}", "", message.content, ""))
            Path(path).write_text("\n".join(lines), encoding="utf-8", newline="\n")
            QMessageBox.information(
                self, "Conversation exported",
                f"Exported {len(session.messages)} messages to the selected file.",
            )
        except OSError as exc:
            QMessageBox.warning(
                self, "Export failed",
                f"Could not write the selected file ({type(exc).__name__}).",
            )

    def _delete_selected(self):
        session = self._selected_session()
        if session is None:
            return
        if not self._can_delete(session):
            return

        prompt = QMessageBox(self)
        prompt.setWindowTitle("Delete conversation")
        prompt.setText(
            "Create a verified archive copy before deleting this conversation?"
        )
        archive_button = prompt.addButton(
            "Archive then delete", QMessageBox.ButtonRole.AcceptRole
        )
        delete_button = prompt.addButton(
            "Delete without archive", QMessageBox.ButtonRole.DestructiveRole
        )
        prompt.addButton(QMessageBox.StandardButton.Cancel)
        prompt.setDefaultButton(archive_button)
        prompt.exec()
        choice = prompt.clickedButton()
        if choice not in (archive_button, delete_button):
            return

        if choice is archive_button:
            try:
                if self._archive_before_delete is None:
                    raise RuntimeError("Conversation archive is not configured")
                self._archive_before_delete(session)
            except Exception as exc:
                answer = QMessageBox.question(
                    self,
                    "Archive failed",
                    "The archive copy could not be verified. The conversation is still intact. "
                    "Do you explicitly want to delete it without a backup?\n\n"
                    + str(exc),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return

        try:
            deleted = self._registry.delete(
                session.session_id, profile_id=session.profile_id
            )
        except (KeyError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Delete failed", str(exc))
            return
        if deleted:
            self._on_delete(session.session_id)
        self.refresh()
