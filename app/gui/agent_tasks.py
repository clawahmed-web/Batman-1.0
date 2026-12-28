"""Qt desktop panel for submitting and tracking consent-gated assistant tasks."""
from __future__ import annotations

import uuid

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QTextEdit, QVBoxLayout, QMessageBox, QLineEdit, QFileDialog,
)

from core.assistant_profiles import initialize_profiles
from core.agent_task_board import AgentTaskBoard, TaskSnapshot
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
        self._history_page = 0
        self._history_page_size = 100
        self._share_page = 0
        self._share_page_size = 100
        root = QVBoxLayout(self)
        title = QLabel("ASSISTANT DELEGATION")
        title.setFont(hud_font(12))
        title.setStyleSheet(f"color: {C.PRI};")
        root.addWidget(title)
        note = QLabel(
            "Send one text task to one or more assistants. Each selected assistant gets "
            "a separate approval request. Approvals appear one at a time in FIFO order; "
            "queued tasks remain independently cancellable. Interrupted tasks are never replayed automatically; "
            "enter replacement text to resubmit."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {C.TEXT_MED};")
        root.addWidget(note)
        recipients = QVBoxLayout()
        recipients.addWidget(QLabel("RECIPIENTS · SELECT ONE OR MORE ASSISTANTS"))
        self.recipient = QListWidget()
        self.recipient.setObjectName("agentTaskRecipients")
        self.recipient.setMaximumHeight(104)
        for profile in initialize_profiles().values():
            if profile.id == sender_profile_id:
                continue
            item = QListWidgetItem(profile.display_name)
            item.setData(Qt.ItemDataRole.UserRole, profile.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.recipient.addItem(item)
        recipients.addWidget(self.recipient)
        root.addLayout(recipients)
        self.task_input = QTextEdit()
        self.task_input.setPlaceholderText(
            "Describe the task to delegate, or enter replacement text for an interrupted task…"
        )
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
        self.cancel_queued_button = QPushButton("CANCEL QUEUED")
        self.cancel_queued_button.setObjectName("agentTaskCancelQueued")
        self.cancel_queued_button.clicked.connect(self._cancel_queued)
        controls.addWidget(self.cancel_queued_button)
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
        history_filters = QHBoxLayout()
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("SEARCH TASK ID, ASSISTANT OR BATCH")
        self.history_search.setObjectName("agentTaskHistorySearch")
        self.history_search.textChanged.connect(self._history_filter_changed)
        history_filters.addWidget(self.history_search, 1)
        self.history_status = QComboBox()
        self.history_status.setObjectName("agentTaskHistoryStatus")
        self.history_status.addItem("ALL STATUS", "all")
        for status in (
            "requesting_approval", "awaiting_approval", "running", "completed",
            "failed", "denied", "cancelled", "interrupted", "resubmitted",
        ):
            self.history_status.addItem(status.upper(), status)
        self.history_status.currentIndexChanged.connect(self._history_filter_changed)
        history_filters.addWidget(self.history_status)
        self.export_history_button = QPushButton("EXPORT HISTORY")
        self.export_history_button.clicked.connect(self._export_history)
        history_filters.addWidget(self.export_history_button)
        self.share_result_button = QPushButton("SHARE RESULT")
        self.share_result_button.setObjectName("agentTaskShareResult")
        self.share_result_button.clicked.connect(self._share_selected_result)
        history_filters.addWidget(self.share_result_button)
        self.delete_record_button = QPushButton("DELETE SELECTED")
        self.delete_record_button.clicked.connect(self._delete_selected_record)
        history_filters.addWidget(self.delete_record_button)
        root.addLayout(history_filters)
        history_paging = QHBoxLayout()
        self.history_previous = QPushButton("← NEWER")
        self.history_previous.setObjectName("agentTaskHistoryPrevious")
        self.history_previous.clicked.connect(self._previous_history_page)
        history_paging.addWidget(self.history_previous)
        self.history_page_label = QLabel("HISTORY PAGE 1")
        self.history_page_label.setObjectName("agentTaskHistoryPageLabel")
        history_paging.addWidget(self.history_page_label, 1)
        self.history_next = QPushButton("OLDER →")
        self.history_next.setObjectName("agentTaskHistoryNext")
        self.history_next.clicked.connect(self._next_history_page)
        history_paging.addWidget(self.history_next)
        root.addLayout(history_paging)
        root.addWidget(QLabel("BATCH OVERVIEW · SELECT A GROUP TO FILTER ITS RECIPIENT TASKS"))
        self.batch_overview = QListWidget()
        self.batch_overview.setObjectName("agentTaskBatchOverview")
        self.batch_overview.setMaximumHeight(88)
        self.batch_overview.itemClicked.connect(self._select_batch)
        root.addWidget(self.batch_overview)
        self.tasks = QListWidget()
        self.tasks.setObjectName("agentTaskResults")
        root.addWidget(self.tasks, 1)
        share_heading = QHBoxLayout()
        share_heading.addWidget(QLabel("RESULT-SHARING AUDIT · METADATA ONLY"), 1)
        self.export_share_audit_button = QPushButton("EXPORT SHARE AUDIT")
        self.export_share_audit_button.setObjectName("agentTaskExportShareAudit")
        self.export_share_audit_button.clicked.connect(self._export_share_audit)
        share_heading.addWidget(self.export_share_audit_button)
        root.addLayout(share_heading)
        self.share_audit = QListWidget()
        self.share_audit.setObjectName("agentTaskShareAudit")
        self.share_audit.setMaximumHeight(88)
        share_paging = QHBoxLayout()
        self.share_previous = QPushButton("← NEWER SHARES")
        self.share_previous.setObjectName("agentTaskSharePrevious")
        self.share_previous.clicked.connect(self._previous_share_page)
        share_paging.addWidget(self.share_previous)
        self.share_page_label = QLabel("SHARE AUDIT PAGE 1")
        self.share_page_label.setObjectName("agentTaskSharePageLabel")
        share_paging.addWidget(self.share_page_label, 1)
        self.share_next = QPushButton("OLDER SHARES →")
        self.share_next.setObjectName("agentTaskShareNext")
        self.share_next.clicked.connect(self._next_share_page)
        share_paging.addWidget(self.share_next)
        root.addWidget(self.share_audit)
        root.addLayout(share_paging)
        self.revoke_share_button = QPushButton("REVOKE PENDING SHARE")
        self.revoke_share_button.setObjectName("agentTaskRevokeShare")
        self.revoke_share_button.clicked.connect(self._revoke_selected_share)
        root.addWidget(self.revoke_share_button)
        self._apply_accessibility_metadata()
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()


    def _apply_accessibility_metadata(self):
        """Give every interactive task-panel control a stable spoken label."""
        # Older test/extension panel doubles may not yet expose pagination controls.
        for name, label, description in (
            ("history_previous", "Show newer task history page", "Move to the preceding page of persisted task metadata."),
            ("history_next", "Show older task history page", "Move to the next page of persisted task metadata."),
            ("history_page_label", "Task history page position", "Shows the current page and total matching persisted task records."),
            ("share_previous", "Show newer result-share audit page", "Move to the preceding page of result-share metadata."),
            ("share_next", "Show older result-share audit page", "Move to the next page of result-share metadata."),
            ("share_page_label", "Result-share audit page position", "Shows the current result-share audit page and total records."),
        ):
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setAccessibleName(label)
                widget.setAccessibleDescription(description)
        controls = (
            (self.recipient, "Task recipients",
             "Select one or more assistants. Each recipient receives a separate approval request."),
            (self.task_input, "Task instructions",
             "Enter the task text sent independently to each selected assistant."),
            (self.submit_button, "Send task",
             "Submit the task to every checked assistant. Empty task text is not sent."),
            (self.status_label, "Task submission status",
             "Reports whether task requests were created or an action was blocked."),
            (self.cancel_button, "Cancel selected pending task",
             "Withdraw the selected task while its approval is still pending."),
            (self.cancel_queued_button, "Cancel queued approvals",
             "Cancel all requests waiting in the approval queue after confirmation."),
            (self.retry_button, "Retry selected failed task",
             "Create a retry for the selected failed task."),
            (self.recover_button, "Resubmit interrupted task",
             "Submit replacement text for the selected interrupted task."),
            (self.retention_days, "Task history retention period",
             "Choose how long task metadata is retained."),
            (self.prune_button, "Apply task history retention",
             "Delete task metadata older than the selected retention period."),
            (self.clear_history_button, "Clear task history",
             "Delete all saved task metadata after confirmation."),
            (self.history_search, "Search task history",
             "Filter task history by task ID, assistant or batch."),
            (self.history_status, "Filter task history by status",
             "Show all tasks or only tasks in the selected status."),
            (self.export_history_button, "Export task history",
             "Export filtered task metadata as JSON or CSV."),
            (self.share_result_button, "Share selected completed result",
             "Request approval before sharing a completed task result with one assistant."),
            (self.delete_record_button, "Delete selected task record",
             "Delete the selected task metadata after confirmation."),
            (self.batch_overview, "Task batch overview",
             "Select a batch to filter the task list to its recipients."),
            (self.tasks, "Task results and history",
             "Select a task to inspect its status or use an available task action."),
            (getattr(self, "export_share_audit_button", None), "Export result-share audit metadata", "Export every result-share audit record owned by this assistant as JSON or CSV."),
            (self.share_audit, "Result sharing audit",
             "Review metadata for result-sharing requests."),
            (self.revoke_share_button, "Revoke pending result share",
             "Withdraw the selected pending result-share request after confirmation."),
        )
        for widget, name, description in controls:
            if widget is None:
                continue
            widget.setAccessibleName(name)
            widget.setAccessibleDescription(description)

    @staticmethod
    def _set_item_accessibility(item, accessible_text: str, accessible_description: str) -> None:
        """Expose concise, privacy-conscious metadata for a dynamic history row."""
        item.setData(Qt.ItemDataRole.AccessibleTextRole, accessible_text)
        item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, accessible_description)

    def _selected_recipients(self):
        return tuple(
            self.recipient.item(index).data(Qt.ItemDataRole.UserRole)
            for index in range(self.recipient.count())
            if self.recipient.item(index).checkState() == Qt.CheckState.Checked
        )

    def _submit(self):
        task = self.task_input.toPlainText()
        if not task.strip():
            self.status_label.setText("NOT SENT · ENTER TASK TEXT")
            self.task_input.setFocus()
            return
        recipients = self._selected_recipients()
        if not recipients:
            self.status_label.setText("NOT SENT · SELECT AT LEAST ONE RECIPIENT")
            return
        batch_id = uuid.uuid4().hex
        submitted = []
        failures = []
        for recipient in recipients:
            try:
                ticket = self._board.submit(recipient, task, batch_id=batch_id)
                if ticket.status == "denied" and ticket.future.done():
                    try:
                        ticket.future.result()
                    except PermissionError as exc:
                        if "recipient_unavailable" in str(exc):
                            failures.append((recipient, "assistant unavailable"))
                            continue
                submitted.append((recipient, ticket))
            except Exception as exc:
                failures.append((recipient, str(exc)))
        if submitted:
            self.task_input.clear()
            names = ", ".join(recipient.upper() for recipient, _ticket in submitted)
            status = f"REQUESTS CREATED {len(submitted)}/{len(recipients)} · BATCH {batch_id[:8]} · {names}"
            if failures:
                status += " · FAILED: " + ", ".join(
                    f"{recipient.upper()} ({reason})" for recipient, reason in failures
                )
            self.status_label.setText(status)
        else:
            self.status_label.setText(
                "NOT SENT · " + "; ".join(
                    f"{recipient.upper()}: {reason}" for recipient, reason in failures
                )
            )
        self.refresh()

    def _select_batch(self, item):
        batch_id = item.data(Qt.ItemDataRole.UserRole)
        if batch_id:
            self.history_search.setText(batch_id)

    def _share_selected_result(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SHARE BLOCKED · SELECT A COMPLETED RESULT")
            return
        recipients = self._selected_recipients()
        if len(recipients) != 1:
            self.status_label.setText("SHARE BLOCKED · SELECT EXACTLY ONE RECIPIENT")
            return
        snapshot = next((row for row in self._board.snapshots() if row.task_id == task_id), None)
        if snapshot is None or snapshot.status != "completed" or not snapshot.result.strip():
            self.status_label.setText("SHARE BLOCKED · RESULT IS NOT AVAILABLE")
            return
        recipient = recipients[0]
        answer = QMessageBox.question(
            self, "Share completed result?",
            f"Send the result from task {task_id[:8]} to {recipient.upper()}? "
            "This creates a separate approval request for the recipient. "
            "Only sharing metadata is saved; result text is not written to SQLite.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.status_label.setText("SHARE CANCELLED")
            return
        try:
            ticket = self._board.share_result(task_id, recipient, confirmed=True)
        except Exception as exc:
            self.status_label.setText(f"SHARE BLOCKED · {exc}")
            return
        self.status_label.setText(
            f"SHARE REQUEST CREATED · {recipient.upper()} · APPROVAL REQUIRED · {ticket.task_id[:8]}"
        )
        self.refresh()

    def _revoke_selected_share(self):
        item = self.share_audit.currentItem()
        if item is None:
            self.status_label.setText("REVOKE BLOCKED · SELECT A PENDING SHARE")
            return
        share_id = item.data(Qt.ItemDataRole.UserRole)
        if not share_id:
            self.status_label.setText("REVOKE BLOCKED · SHARE ID UNAVAILABLE")
            return
        if item.data(Qt.ItemDataRole.UserRole + 1) not in {"requesting_approval", "awaiting_approval"}:
            self.status_label.setText("REVOKE BLOCKED · SHARE IS NO LONGER PENDING")
            return
        answer = QMessageBox.question(
            self, "Revoke pending share?",
            "Withdraw this result-share request before the recipient approves or starts it? "
            "The recipient will not receive the shared result if withdrawal succeeds.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.status_label.setText("REVOKE CANCELLED")
            return
        try:
            revoked = self._board.revoke_result_share(share_id, confirmed=True)
        except Exception as exc:
            self.status_label.setText(f"REVOKE BLOCKED · {exc}")
            self.refresh()
            return
        self.status_label.setText("SHARE REVOKED" if revoked else "REVOKE FAILED · request may have changed")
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

    def _cancel_queued(self):
        reply = QMessageBox.question(
            self, "CANCEL QUEUED APPROVALS",
            "Cancel every request still waiting in the approval queue? "
            "The approval currently shown will remain untouched.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        count = self._board.cancel_queued()
        self.status_label.setText(
            f"CANCELLED {count} QUEUED REQUESTS" if count
            else "NO QUEUED REQUESTS TO CANCEL"
        )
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
        snapshot = next(
            (row for row in self._board.snapshots() if row.task_id == task_id), None
        )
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
        self.status_label.setText(
            f"NEW TASK SUBMITTED · {ticket.task_id[:8]} · approval required"
        )
        self.refresh()

    def _prune_history(self):
        days = int(self.retention_days.currentData())
        answer = QMessageBox.question(
            self,
            "Apply task-history retention?",
            f"Delete terminal task metadata older than {days} days for this assistant? "
            "This is a manual bulk deletion and cannot be undone. Export the history first if you need a copy.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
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

    def _export_history(self):
        selected_filter = self.history_status.currentData()
        path, _selected = QFileDialog.getSaveFileName(
            self, "Export assistant task metadata", "batman-task-history.json",
            "JSON metadata (*.json);;CSV metadata (*.csv)",
        )
        if not path:
            return
        export_format = "csv" if path.lower().endswith(".csv") else "json"
        if not path.lower().endswith((".csv", ".json")):
            path += "." + export_format
        try:
            exported = self._board.write_history_export(
                path,
                format=export_format,
                query=self.history_search.text().strip(),
                status=selected_filter,
            )
        except Exception as exc:
            self.status_label.setText(f"EXPORT FAILED · {exc}")
            return
        from pathlib import Path
        self.status_label.setText(
            f"METADATA EXPORTED · {exported} RECORDS · {Path(path).name}"
        )

    def _export_share_audit(self):
        path, _selected = QFileDialog.getSaveFileName(
            self, "Export result-sharing audit metadata",
            "batman-result-share-audit.json",
            "JSON metadata (*.json);;CSV metadata (*.csv)",
        )
        if not path:
            return
        export_format = "csv" if path.lower().endswith(".csv") else "json"
        if not path.lower().endswith((".csv", ".json")):
            path += "." + export_format
        try:
            exported = self._board.write_result_share_export(
                path, format=export_format,
            )
        except Exception as exc:
            self.status_label.setText(f"SHARE AUDIT EXPORT FAILED · {exc}")
            return
        from pathlib import Path
        self.status_label.setText(
            f"SHARE AUDIT EXPORTED · {exported} RECORDS · {Path(path).name}"
        )

    def _delete_selected_record(self):
        task_id = self._selected_task_id()
        if not task_id:
            self.status_label.setText("SELECT A HISTORY RECORD")
            return
        answer = QMessageBox.question(
            self, "Delete task record?",
            "Delete this task's saved metadata? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self._board.delete_history_record(task_id):
            self.status_label.setText("HISTORY RECORD DELETED")
        else:
            self.status_label.setText("DELETE BLOCKED · active or not owned by this assistant")
        self.refresh()

    def _sync_action_availability(self, snapshots, share_events) -> None:
        """Keep task actions and their spoken guidance aligned with the current selection."""
        task_id = self._selected_task_id()
        selected = next((row for row in snapshots if row.task_id == task_id), None)
        share_item = self.share_audit.currentItem()
        share_id = (
            share_item.data(Qt.ItemDataRole.UserRole)
            if share_item is not None else None
        )
        selected_share = next(
            (event for event in share_events if event["share_id"] == share_id), None
        )
        recipient_count = len(self._selected_recipients())
        status = selected.status if selected is not None else None
        can_cancel = status in {"requesting_approval", "awaiting_approval"}
        can_retry = status in {"failed", "denied", "cancelled"}
        can_resubmit = status == "interrupted"
        can_share = bool(
            selected is not None and status == "completed"
            and selected.result.strip() and recipient_count == 1
        )
        can_delete = bool(
            selected is not None
            and status not in {"requesting_approval", "awaiting_approval", "running"}
        )
        share_status = selected_share["status"] if selected_share is not None else None
        can_revoke = share_status in {"requesting_approval", "awaiting_approval"}
        queued_count = sum(
            1 for row in snapshots if row.approval_state == "queued"
        )

        self.cancel_button.setEnabled(can_cancel)
        self.retry_button.setEnabled(can_retry)
        self.recover_button.setEnabled(can_resubmit)
        self.share_result_button.setEnabled(can_share)
        self.delete_record_button.setEnabled(can_delete)
        self.revoke_share_button.setEnabled(can_revoke)
        self.cancel_queued_button.setEnabled(True)

        task_label = f"Selected task {task_id[:8]}" if task_id else "No task selected"
        self.cancel_button.setAccessibleDescription(
            f"{task_label}. " + (
                "Cancel is available while approval is pending."
                if can_cancel else "Cancel is unavailable because no cancellable approval is selected."
            )
        )
        self.retry_button.setAccessibleDescription(
            f"{task_label}. " + (
                "Retry is available for failed, denied or cancelled tasks."
                if can_retry else "Retry is available only for failed, denied or cancelled tasks."
            )
        )
        self.recover_button.setAccessibleDescription(
            f"{task_label}. " + (
                "Enter replacement task text to resubmit this interrupted task."
                if can_resubmit else "Resubmission is available only for an interrupted task."
            )
        )
        self.share_result_button.setAccessibleDescription(
            f"{task_label}. " + (
                "A completed result is selected and exactly one recipient is selected; sender confirmation and recipient approval are still required."
                if can_share else "Select a completed result and exactly one recipient to request sharing approval."
            )
        )
        self.delete_record_button.setAccessibleDescription(
            f"{task_label}. " + (
                "Delete is available for terminal task records only."
                if can_delete else "Active tasks cannot be deleted from history."
            )
        )
        self.revoke_share_button.setAccessibleDescription(
            "Selected share is pending; revocation still requires explicit confirmation."
            if can_revoke else "Select a pending result-share request to revoke it."
        )
        self.cancel_queued_button.setAccessibleDescription(
            f"{queued_count} queued approval request(s) are visible in task history. The live queue is checked again when you activate this action; active approvals are not affected."
            if queued_count else "No queued requests are visible in task history. Activate to check the live queue; active approvals are not affected."
        )

    def _history_filter_changed(self, *_args):
        self._history_page = 0
        self.refresh()

    def _previous_history_page(self):
        self._history_page = max(0, self._history_page - 1)
        self.refresh()

    def _next_history_page(self):
        self._history_page += 1
        self.refresh()

    def _previous_share_page(self):
        self._share_page = max(0, self._share_page - 1)
        self.refresh()

    def _next_share_page(self):
        self._share_page += 1
        self.refresh()

    def refresh(self):
        selected_task_id = self._selected_task_id()
        selected_share_id = (
            self.share_audit.currentItem().data(Qt.ItemDataRole.UserRole)
            if self.share_audit.currentItem() is not None else None
        )
        selected_batch_id = (
            self.batch_overview.currentItem().data(Qt.ItemDataRole.UserRole)
            if self.batch_overview.currentItem() is not None else None
        )
        all_snapshots = self._board.snapshots()
        self.batch_overview.clear()
        groups = {}
        for item in all_snapshots:
            if item.batch_id:
                groups.setdefault(item.batch_id, []).append(item)
        for batch_id, rows in sorted(groups.items(), key=lambda pair: pair[0], reverse=True):
            counts = {}
            for row in rows:
                counts[row.status] = counts.get(row.status, 0) + 1
            summary = " · ".join(
                f"{key.upper()} {value}" for key, value in sorted(counts.items())
            )
            group_item = QListWidgetItem(
                f"BATCH {batch_id[:8]} · {len(rows)} RECIPIENTS · {summary}"
            )
            group_item.setData(Qt.ItemDataRole.UserRole, batch_id)
            self._set_item_accessibility(
                group_item,
                f"Batch {batch_id[:8]}, {len(rows)} recipient tasks",
                f"Task batch {batch_id[:8]}. Recipient count: {len(rows)}. Status counts: {summary}. Select to filter the task history.",
            )
            self.batch_overview.addItem(group_item)
            if batch_id == selected_batch_id:
                self.batch_overview.setCurrentItem(group_item)
        query = self.history_search.text().strip()
        status = self.history_status.currentData()
        total_records = self._board.count_history(query, status=status)
        page_count = max(1, (total_records + self._history_page_size - 1) // self._history_page_size)
        self._history_page = min(self._history_page, page_count - 1)
        offset = self._history_page * self._history_page_size
        page_records = self._board.search_history(
            query, status=status, limit=self._history_page_size, offset=offset,
        )
        snapshot_by_id = {item.task_id: item for item in all_snapshots}
        live_ticket_order = {
            item.task_id: index for index, item in enumerate(all_snapshots)
        }
        # Preserve the live approval FIFO within the visible page. The SQL
        # order still determines page membership and stable history boundaries.
        page_records = tuple(sorted(
            page_records,
            key=lambda record: (
                (0, live_ticket_order[record.task_id])
                if record.task_id in live_ticket_order
                else (1, -record.created_at, record.task_id)
            ),
        ))
        self.tasks.clear()
        for record in page_records:
            live = snapshot_by_id.get(record.task_id)
            item = TaskSnapshot(
                task_id=record.task_id,
                recipient=record.recipient_profile,
                status=record.status,
                result=live.result if live is not None else "",
                batch_id=record.batch_id,
                approval_state=live.approval_state if live is not None else "",
            )
            batch_label = f"BATCH {item.batch_id[:8]} · " if item.batch_id else ""
            line = f"{batch_label}{item.recipient.upper()} · {item.status.upper()} · {item.task_id[:8]}"
            if item.approval_state == "active":
                line += " · APPROVAL SHOWN"
            elif item.approval_state == "queued":
                line += " · QUEUED FOR APPROVAL"
            if item.status == 'interrupted':
                line += "\nOriginal task text not saved · enter replacement text above"
            if item.result:
                line += f"\n{item.result}"
            row = QListWidgetItem(line)
            row.setData(Qt.ItemDataRole.UserRole, item.task_id)
            batch_context = f", batch {item.batch_id[:8]}" if item.batch_id else ""
            result_context = " A result is available." if item.result else ""
            interrupted_context = (
                " Original task text was not retained; enter replacement text to resubmit."
                if item.status == "interrupted" else ""
            )
            self._set_item_accessibility(
                row,
                f"{item.recipient.upper()} task {item.task_id[:8]} — {item.status.upper()}",
                f"Assistant: {item.recipient}. Status: {item.status}. Approval: {item.approval_state or 'not applicable'}{batch_context}.{result_context}{interrupted_context} Task and result contents are intentionally omitted from accessibility metadata.",
            )
            self.tasks.addItem(row)
            if item.task_id == selected_task_id:
                self.tasks.setCurrentItem(row)
        first = offset + 1 if total_records else 0
        last = min(offset + len(page_records), total_records)
        self.history_page_label.setText(
            f"HISTORY {first}–{last} OF {total_records} · PAGE {self._history_page + 1}/{page_count}"
        )
        self.history_previous.setEnabled(self._history_page > 0)
        self.history_next.setEnabled(self._history_page + 1 < page_count)
        total_shares = self._board.count_result_share_events()
        share_page_count = max(
            1, (total_shares + self._share_page_size - 1) // self._share_page_size
        )
        self._share_page = min(self._share_page, share_page_count - 1)
        share_offset = self._share_page * self._share_page_size
        share_events = self._board.result_share_events(
            limit=self._share_page_size, offset=share_offset,
        )
        share_first = share_offset + 1 if total_shares else 0
        share_last = min(share_offset + len(share_events), total_shares)
        self.share_page_label.setText(
            f"SHARES {share_first}–{share_last} OF {total_shares} · "
            f"PAGE {self._share_page + 1}/{share_page_count}"
        )
        self.share_previous.setEnabled(self._share_page > 0)
        self.share_next.setEnabled(self._share_page + 1 < share_page_count)
        self.share_audit.clear()
        for event in share_events:
            audit_item = QListWidgetItem(
                f"{event['source_task_id'][:8]} → {event['recipient_profile'].upper()} · "
                f"{event['status'].upper()} · SHARE {event['share_id'][:8]}"
            )
            audit_item.setData(Qt.ItemDataRole.UserRole, event["share_id"])
            audit_item.setData(Qt.ItemDataRole.UserRole + 1, event["status"])
            self._set_item_accessibility(
                audit_item,
                f"Result share {event['share_id'][:8]} — {event['status'].upper()}",
                f"Source task {event['source_task_id'][:8]}. Recipient assistant: {event['recipient_profile']}. Share status: {event['status']}. This audit entry contains metadata only, not shared result text.",
            )
            self.share_audit.addItem(audit_item)
            if event["share_id"] == selected_share_id:
                self.share_audit.setCurrentItem(audit_item)
        self._sync_action_availability(all_snapshots, share_events)

    def closeEvent(self, event):
        # Closing this non-modal dialog hides it but does not destroy it.
        # Stop its polling timer so a closed panel cannot touch a temporary
        # profile database after the owning window/test has torn it down.
        timer = getattr(self, "_timer", None)
        if timer is not None:
            timer.stop()
        super().closeEvent(event)
