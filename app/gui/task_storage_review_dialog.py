"""User-facing review and verified export for desktop background-task bundles."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout,
)

from core.task_bundle_export import TaskBundleExportService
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

        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)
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

    def _sync_actions(self) -> None:
        self._export_selected.setEnabled(bool(self._selected_task_ids()))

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
