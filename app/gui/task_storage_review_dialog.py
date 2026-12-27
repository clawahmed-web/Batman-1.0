"""User-facing review and verified export for desktop background-task bundles."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout,
)

from core.task_bundle_export import TaskBundleExportService
from core.task_bundle_delete import TaskBundleDeleteService
from core.task_bundle_review import TaskBundleReviewService
from core.tasks.desktop import reports_dir, tasks_dir


class TaskStorageReviewDialog(QDialog):
    """Select terminal task bundles and export them without altering originals."""

    def __init__(self, *, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN — Background Task Storage")
        self.setMinimumSize(680, 480)
        self.resize(820, 620)
        self._review = TaskBundleReviewService(tasks_dir(), reports_dir())
        self._export = TaskBundleExportService(tasks_dir(), reports_dir())
        self._deleted_available = False

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Each row represents one task bundle: task record, checkpoints, working "
            "files and its generated report when available. Active tasks and bundles "
            "with unresolved file-safety issues cannot be exported. Export copies and "
            "verifies files; originals are retained."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self._summary = QLabel()
        self._summary.setAccessibleName("Background task storage inventory summary")
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._list = QListWidget()
        self._list.setAccessibleName("Select terminal background task bundles to export")
        self._list.itemChanged.connect(lambda *_: self._sync_actions())
        layout.addWidget(self._list, 1)

        actions = QHBoxLayout()
        self._refresh = QPushButton("REFRESH TASK INVENTORY")
        self._refresh.setAccessibleDescription(
            "Re-scan task records, checkpoints, working files and generated reports without changing them."
        )
        self._refresh.clicked.connect(self.refresh)
        actions.addWidget(self._refresh)

        self._export_selected = QPushButton("EXPORT SELECTED TASK BUNDLES")
        self._export_selected.setAccessibleDescription(
            "Copy selected terminal task bundles to a folder you choose and verify every copied file with SHA-256."
        )
        self._export_selected.clicked.connect(self.export_selected)
        actions.addWidget(self._export_selected)

        self._delete_selected = QPushButton("MOVE SELECTED TO DELETED ITEMS")
        self._delete_selected.setAccessibleDescription(
            "Move selected terminal task bundles to reversible Deleted Items quarantine after confirmation. "
            "Active tasks and tasks with unresolved inventory issues are protected."
        )
        self._delete_selected.clicked.connect(self.delete_selected)
        actions.addWidget(self._delete_selected)

        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)

        layout.addWidget(QLabel("DELETED ITEMS — RESTORE ORIGINAL TASK FILES"))
        self._deleted_status = QLabel("Deleted Items inventory has not been checked.")
        self._deleted_status.setAccessibleName("Deleted Items inventory status")
        self._deleted_status.setWordWrap(True)
        layout.addWidget(self._deleted_status)
        self._deleted_list = QListWidget()
        self._deleted_list.setAccessibleName("Previously deleted task bundles available for restoration")
        self._deleted_list.itemSelectionChanged.connect(self._sync_actions)
        layout.addWidget(self._deleted_list)
        self._restore_selected = QPushButton("RESTORE SELECTED TASK")
        self._restore_selected.setAccessibleDescription(
            "Restore the selected task bundle from Deleted Items without overwriting existing files."
        )
        self._restore_selected.clicked.connect(self.restore_selected)
        layout.addWidget(self._restore_selected)
        self.refresh()

    def refresh(self) -> None:
        self._list.clear()
        inventory = self._review.scan()
        self._summary.setText(
            f"{len(inventory.bundles)} task bundle(s) · "
            f"{inventory.file_count} file(s) · "
            f"{inventory.measured_bytes / (1024 ** 2):.2f} MB measured · "
            f"{'complete' if inventory.complete else 'review required'}"
        )
        for bundle in inventory.bundles:
            size = f"{bundle.measured_bytes / (1024 ** 2):.2f} MB"
            state = "ACTIVE — protected" if bundle.active else bundle.status.upper()
            issue = " · REVIEW REQUIRED" if bundle.review_required else ""
            item = QListWidgetItem(
                f"{bundle.title} · {bundle.assistant} · {state} · "
                f"{bundle.file_count} file(s) · {size}{issue}"
            )
            item.setData(Qt.ItemDataRole.UserRole, bundle.task_id)
            if bundle.active or bundle.review_required:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
                if bundle.issues:
                    item.setToolTip("\n".join(bundle.issues))
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
            self._list.addItem(item)
        if inventory.issues:
            self._summary.setToolTip("\n".join(inventory.issues))
        self.refresh_deleted()
        self._sync_actions()

    def _selected_task_ids(self) -> list[str]:
        selected = []
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                task_id = item.data(Qt.ItemDataRole.UserRole)
                if task_id:
                    selected.append(str(task_id))
        return selected

    def refresh_deleted(self) -> None:
        self._deleted_list.clear()
        self._deleted_available = False
        service = TaskBundleDeleteService(tasks_dir(), reports_dir())
        try:
            entries = service.list_deleted()
        except Exception as exc:
            # An unsafe, unreadable or malformed quarantine must never crash
            # the whole storage-review dialog or look like an empty inventory.
            item = QListWidgetItem(
                f"UNAVAILABLE — REVIEW REQUIRED ({type(exc).__name__})"
            )
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            item.setToolTip(str(exc))
            self._deleted_list.addItem(item)
            self._deleted_status.setText(
                "Deleted Items could not be inspected safely. No restore or purge action is available. "
                "Preserve the quarantine folder and review the reported issue before changing it."
            )
            self._deleted_status.setToolTip(str(exc))
            self._sync_actions()
            return
        self._deleted_available = True
        self._deleted_status.setText(
            f"{len(entries)} quarantined task bundle(s) available for review and restore."
        )
        self._deleted_status.setToolTip("")
        for entry in entries:
            task_id = str(entry.get("task_id") or "")
            item = QListWidgetItem(
                f"{entry.get('title') or task_id} · {entry.get('assistant') or 'Unknown'} · "
                f"{entry.get('status') or 'unknown'}"
            )
            item.setData(Qt.ItemDataRole.UserRole, task_id)
            self._deleted_list.addItem(item)

    def _selected_deleted_task_id(self) -> str | None:
        item = self._deleted_list.currentItem()
        return str(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _sync_actions(self) -> None:
        selected = bool(self._selected_task_ids())
        self._export_selected.setEnabled(selected)
        self._delete_selected.setEnabled(selected)
        self._restore_selected.setEnabled(
            self._deleted_available and bool(self._selected_deleted_task_id())
        )

    def delete_selected(self) -> None:
        task_ids = self._selected_task_ids()
        if not task_ids:
            return
        answer = QMessageBox.question(
            self,
            "Move task bundles to Deleted Items?",
            f"Move {len(task_ids)} selected task bundle(s) to Deleted Items? "
            "The original files will be quarantined, not permanently erased, and can be restored. "
            "Active tasks and bundles with unresolved issues are protected.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        from core.tasks import desktop
        service = TaskBundleDeleteService(
            tasks_dir(), reports_dir(), task_engine=desktop.engine()
        )
        moved = []
        failed = []
        for task_id in task_ids:
            try:
                service.delete(task_id, confirmed=True)
                moved.append(task_id)
            except (OSError, ValueError, RuntimeError, PermissionError) as exc:
                failed.append(f"{task_id}: {exc}")
        summary = f"Moved {len(moved)} of {len(task_ids)} task bundle(s) to Deleted Items."
        if failed:
            summary += "\n\nNot moved:\n" + "\n".join(failed)
            QMessageBox.warning(self, "Task deletion result", summary)
        else:
            QMessageBox.information(self, "Task deletion result", summary)
        self.refresh()

    def restore_selected(self) -> None:
        task_id = self._selected_deleted_task_id()
        if not task_id:
            return
        answer = QMessageBox.question(
            self,
            "Restore task bundle?",
            f"Restore task {task_id} from Deleted Items? Existing files will never be overwritten.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        from core.tasks import desktop
        service = TaskBundleDeleteService(
            tasks_dir(), reports_dir(), task_engine=desktop.engine()
        )
        try:
            service.restore(task_id, confirmed=True)
            QMessageBox.information(self, "Task restored", f"Task {task_id} was restored.")
        except (OSError, ValueError, RuntimeError, PermissionError) as exc:
            QMessageBox.warning(self, "Task restore failed", str(exc))
        self.refresh()

    def export_selected(self) -> None:
        task_ids = self._selected_task_ids()
        if not task_ids:
            return
        destination = QFileDialog.getExistingDirectory(
            self, "Choose destination for task bundle exports", str(Path.home())
        )
        if not destination:
            return

        exported = []
        failed = []
        for task_id in task_ids:
            try:
                target = self._export.export(task_id, destination)
                exported.append(str(target))
            except (OSError, ValueError, RuntimeError) as exc:
                failed.append(f"{task_id}: {exc}")

        summary = f"Exported and verified {len(exported)} of {len(task_ids)} selected task bundle(s)."
        if exported:
            summary += "\n\n" + "\n".join(exported)
        if failed:
            summary += "\n\nNot exported:\n" + "\n".join(failed)
        if failed:
            QMessageBox.warning(self, "Task bundle export result", summary)
        else:
            QMessageBox.information(self, "Task bundle export result", summary)
        self.refresh()
