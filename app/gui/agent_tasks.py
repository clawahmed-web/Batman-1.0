"""Qt desktop panel for submitting and tracking consent-gated assistant tasks."""
from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QTextEdit, QVBoxLayout, QMessageBox,
)

from core.assistant_profiles import initialize_profiles
from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore
from gui.theme import C
from gui.style import hud_font


class AgentTaskPanel(QDialog):
    def __init__(self, runtime, sender_profile_id: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN · ASSISTANT TASKS")
        self.setMinimumSize(560, 520)
        self.setModal(False)
        self._history_store = TaskHistoryStore()
        self._board = AgentTaskBoard(runtime, sender_profile_id, self._history_store)
        root = QVBoxLayout(self)
        title = QLabel("ASSISTANT DELEGATION")
        title.setFont(hud_font(12))
        title.setStyleSheet(f"color: {C.PRI};")
        root.addWidget(title)
        note = QLabel(
            "Send a text task to another assistant. Cross-assistant tasks remain "
            "blocked until you approve them in the permission prompt."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {C.TEXT_MED};")
        root.addWidget(note)
        row = QHBoxLayout()
        row.addWidget(QLabel("RECIPIENT"))
        self.recipient = QComboBox()
        for profile in initialize_profiles().values():
            if profile.id != sender_profile_id:
                self.recipient.addItem(profile.display_name, profile.id)
        row.addWidget(self.recipient, 1)
        root.addLayout(row)
        self.task_input = QTextEdit()
        self.task_input.setPlaceholderText("Describe the task to delegate…")
        self.task_input.setMaximumHeight(110)
        root.addWidget(self.task_input)
        actions = QHBoxLayout()
        self.submit_button = QPushButton("SEND TASK")
        self.submit_button.clicked.connect(self._submit)
        actions.addWidget(self.submit_button)
        self.status_label = QLabel("READY")
        actions.addWidget(self.status_label, 1)
        root.addLayout(actions)
        controls = QHBoxLayout()
        self.cancel_button = QPushButton("CANCEL PENDING")
        self.cancel_button.clicked.connect(self._cancel_selected)
        controls.addWidget(self.cancel_button)
        self.retry_button = QPushButton("RETRY FAILED")
        self.retry_button.clicked.connect(self._retry_selected)
        controls.addWidget(self.retry_button)
        self.recover_button = QPushButton("RESUBMIT INTERRUPTED")
        self.recover_button.clicked.connect(self._resubmit_interrupted)
        controls.addWidget(self.recover_button)
        root.addLayout(controls)
        retention = QHBoxLayout()
        retention.addWidget(QLabel("KEEP HISTORY"))
        self.retention_days = QComboBox()
        for days in (7, 30, 90, 365):
            self.retention_days.addItem(f"{days} DAYS", days)
        self.retention_days.setCurrentIndex(1)
        retention.addWidget(self.retention_days)
        self.prune_button = QPushButton("APPLY RETENTION")
        self.prune_button.clicked.connect(self._prune_history)
        retention.addWidget(self.prune_button)
        self.clear_history_button = QPushButton("CLEAR HISTORY")
        self.clear_history_button.clicked.connect(self._clear_history)
        retention.addWidget(self.clear_history_button)
        root.addLayout(retention)
        self.tasks = QListWidget()
        self.tasks.setObjectName("agentTaskResults")
        root.addWidget(self.tasks, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _submit(self):
        task = self.task_input.toPlainText()
        recipient = self.recipient.currentData()
        try:
            ticket = self._board.submit(recipient, task)
        except Exception as exc:
            self.status_label.setText(f"NOT SENT · {exc}")
            return
        self.task_input.clear()
        self.status_label.setText(f"SUBMITTED · {ticket.task_id[:8]}")
        self.refresh()

    def _selected_task_id(self):
        item = self.tasks.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _cancel_selected(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT A TASK")
            return
        if self._board.cancel(task_id):
            self.status_label.setText("CANCELLED · approval withdrawn")
        else:
            self.status_label.setText("NOT CANCELLABLE · already running or finished")
        self.refresh()

    def _retry_selected(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT A TASK")
            return
        try:
            ticket = self._board.retry(task_id)
        except Exception as exc:
            self.status_label.setText(f"RETRY BLOCKED · {exc}")
            return
        self.status_label.setText(f"RETRY SUBMITTED · {ticket.task_id[:8]}")
        self.refresh()

    def _resubmit_interrupted(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT AN INTERRUPTED TASK")
            return
        snapshot = next((row for row in self._board.snapshots() if row.task_id == task_id), None)
        if snapshot is None or snapshot.status != "interrupted":
            self.status_label.setText("RECOVERY BLOCKED · select an interrupted task")
            return
        replacement = self.task_input.toPlainText()
        if not replacement.strip():
            self.status_label.setText("ENTER TASK TEXT · original content is not stored")
            return
        try:
            ticket = self._board.resubmit_interrupted(task_id, replacement)
        except Exception as exc:
            self.status_label.setText(f"RECOVERY BLOCKED · {exc}")
            return
        self.task_input.clear()
        self.status_label.setText(f"NEW TASK SUBMITTED · {ticket.task_id[:8]} · approval required")
        self.refresh()

    def _prune_history(self):
        days = int(self.retention_days.currentData())
        removed = self._board.prune_history(retention_days=days)
        self.status_label.setText(f"RETENTION APPLIED · {removed} old records removed")
        self.refresh()

    def _clear_history(self):
        answer = QMessageBox.question(
            self, "Clear task history?",
            "Delete all saved task metadata? Active tasks continue running.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self._board.clear_history()
        self.status_label.setText(f"HISTORY CLEARED · {removed} records")
        self.refresh()

    def refresh(self):
        self._board.cleanup_stale()
        snapshots = self._board.snapshots()
        self.tasks.clear()
        for item in snapshots:
            line = f"{item.recipient.upper()} · {item.status.upper()} · {item.task_id[:8]}"
            if item.result:
                line += f"\n{item.result}"
            row = QListWidgetItem(line)
            row.setData(Qt.ItemDataRole.UserRole, item.task_id)
            self.tasks.addItem(row)

"""Qt desktop panel for submitting and tracking consent-gated assistant tasks."""
from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QTextEdit, QVBoxLayout, QMessageBox,
)

from core.assistant_profiles import initialize_profiles
from core.agent_task_board import AgentTaskBoard
from core.task_history_store import TaskHistoryStore
from gui.theme import C
from gui.style import hud_font


class AgentTaskPanel(QDialog):
    def __init__(self, runtime, sender_profile_id: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN · ASSISTANT TASKS")
        self.setMinimumSize(560, 520)
        self.setModal(False)
        self._history_store = TaskHistoryStore()
        self._board = AgentTaskBoard(runtime, sender_profile_id, self._history_store)
        root = QVBoxLayout(self)
        title = QLabel("ASSISTANT DELEGATION")
        title.setFont(hud_font(12))
        title.setStyleSheet(f"color: {C.PRI};")
        root.addWidget(title)
        note = QLabel(
            "Send a text task to another assistant. Cross-assistant tasks remain "
            "blocked until you approve them in the permission prompt."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {C.TEXT_MED};")
        root.addWidget(note)
        row = QHBoxLayout()
        row.addWidget(QLabel("RECIPIENT"))
        self.recipient = QComboBox()
        for profile in initialize_profiles().values():
            if profile.id != sender_profile_id:
                self.recipient.addItem(profile.display_name, profile.id)
        row.addWidget(self.recipient, 1)
        root.addLayout(row)
        self.task_input = QTextEdit()
        self.task_input.setPlaceholderText("Describe the task to delegate…")
        self.task_input.setMaximumHeight(110)
        root.addWidget(self.task_input)
        actions = QHBoxLayout()
        self.submit_button = QPushButton("SEND TASK")
        self.submit_button.clicked.connect(self._submit)
        actions.addWidget(self.submit_button)
        self.status_label = QLabel("READY")
        actions.addWidget(self.status_label, 1)
        root.addLayout(actions)
        controls = QHBoxLayout()
        self.cancel_button = QPushButton("CANCEL PENDING")
        self.cancel_button.clicked.connect(self._cancel_selected)
        controls.addWidget(self.cancel_button)
        self.retry_button = QPushButton("RETRY FAILED")
        self.retry_button.clicked.connect(self._retry_selected)
        controls.addWidget(self.retry_button)
        self.recover_button = QPushButton("RESUBMIT INTERRUPTED")
        self.recover_button.clicked.connect(self._resubmit_interrupted)
        controls.addWidget(self.recover_button)
        root.addLayout(controls)
        retention = QHBoxLayout()
        retention.addWidget(QLabel("KEEP HISTORY"))
        self.retention_days = QComboBox()
        for days in (7, 30, 90, 365):
            self.retention_days.addItem(f"{days} DAYS", days)
        self.retention_days.setCurrentIndex(1)
        retention.addWidget(self.retention_days)
        self.prune_button = QPushButton("APPLY RETENTION")
        self.prune_button.clicked.connect(self._prune_history)
        retention.addWidget(self.prune_button)
        self.clear_history_button = QPushButton("CLEAR HISTORY")
        self.clear_history_button.clicked.connect(self._clear_history)
        retention.addWidget(self.clear_history_button)
        root.addLayout(retention)
        self.tasks = QListWidget()
        self.tasks.setObjectName("agentTaskResults")
        root.addWidget(self.tasks, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _submit(self):
        task = self.task_input.toPlainText()
        recipient = self.recipient.currentData()
        try:
            ticket = self._board.submit(recipient, task)
        except Exception as exc:
            self.status_label.setText(f"NOT SENT · {exc}")
            return
        self.task_input.clear()
        self.status_label.setText(f"SUBMITTED · {ticket.task_id[:8]}")
        self.refresh()

    def _selected_task_id(self):
        item = self.tasks.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _cancel_selected(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT A TASK")
            return
        if self._board.cancel(task_id):
            self.status_label.setText("CANCELLED · approval withdrawn")
        else:
            self.status_label.setText("NOT CANCELLABLE · already running or finished")
        self.refresh()

    def _retry_selected(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT A TASK")
            return
        try:
            ticket = self._board.retry(task_id)
        except Exception as exc:
            self.status_label.setText(f"RETRY BLOCKED · {exc}")
            return
        self.status_label.setText(f"RETRY SUBMITTED · {ticket.task_id[:8]}")
        self.refresh()

    def _resubmit_interrupted(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT AN INTERRUPTED TASK")
            return
        snapshot = next((row for row in self._board.snapshots() if row.task_id == task_id), None)
        if snapshot is None or snapshot.status != "interrupted":
            self.status_label.setText("RECOVERY BLOCKED · select an interrupted task")
            return
        replacement = self.task_input.toPlainText()
        if not replacement.strip():
            self.status_label.setText("ENTER TASK TEXT · original content is not stored")
            return
        try:
            ticket = self._board.resubmit_interrupted(task_id, replacement)
        except Exception as exc:
            self.status_label.setText(f"RECOVERY BLOCKED · {exc}")
            return
        self.task_input.clear()
        self.status_label.setText(f"NEW TASK SUBMITTED · {ticket.task_id[:8]} · approval required")
        self.refresh()

    def _prune_history(self):
        days = int(self.retention_days.currentData())
        removed = self._board.prune_history(retention_days=days)
        self.status_label.setText(f"RETENTION APPLIED · {removed} old records removed")
        self.refresh()

    def _clear_history(self):
        answer = QMessageBox.question(
            self, "Clear task history?",
            "Delete all saved task metadata? Active tasks continue running.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self._board.clear_history()
        self.status_label.setText(f"HISTORY CLEARED · {removed} records")
        self.refresh()

    def refresh(self):
        self._board.cleanup_stale()
        snapshots = self._board.snapshots()
        self.tasks.clear()
        for item in snapshots:
            line = f"{item.recipient.upper()} · {item.status.upper()} · {item.task_id[:8]}"
            if item.result:
                line += f"\n{item.result}"
            row = QListWidgetItem(line)
            row.setData(Qt.ItemDataRole.UserRole, item.task_id)
            self.tasks.addItem(row)

    def _prune_history(self):
        days = int(self.retention_days.currentData())
        removed = self._board.prune_history(retention_days=days)
        self.status_label.setText(f"RETENTION APPLIED · {removed} old records removed")
        self.refresh()

    def _clear_history(self):
        answer = QMessageBox.question(
            self, "Clear task history?",
            "Delete all saved task metadata? Active tasks continue running.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self._board.clear_history()
        self.status_label.setText(f"HISTORY CLEARED · {removed} records")
        self.refresh()
