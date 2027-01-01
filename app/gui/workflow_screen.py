"""Workflows, said in the order they would run - and the truth that nothing runs them.

`core.workflow_model` could validate a workflow, catch a file edited after it was saved, and dry-run
it step by step, and nothing in the interface could reach any of that. Ahmed's rule of 31 Dec makes
that a fault, so this screen is the reachable end: SETUP > WORKFLOWS opens a workflow file, shows
every step in order, names the tools it would use, and says plainly that no executor exists - a
preview that implied otherwise would be a worse lie than no preview.

Nothing is executed here and nothing is deleted. Export writes a new file with its digest; an
existing file is never overwritten silently because the person chooses the path themselves.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (QDialog, QFileDialog, QLabel, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from core import workflow_model
from core.i18n import t


class WorkflowScreen(QDialog):
    """One workflow, step by step, and no pretence that it runs."""

    def __init__(self, path: str = "", parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("workflow.title"))
        self.setMinimumWidth(560)
        self._workflow = None

        layout = QVBoxLayout(self)
        self._name = QLabel("")
        self._name.setWordWrap(True)
        layout.addWidget(self._name)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName("Workflow steps")
        self._body.setAccessibleDescription(
            "Every step of the opened workflow, in the order it would run, and the tools it would use.")
        self._body.setMinimumHeight(240)
        layout.addWidget(self._body)

        self._note = QLabel("")
        self._note.setWordWrap(True)
        layout.addWidget(self._note)

        open_btn = QPushButton("OPEN A WORKFLOW FILE…")
        open_btn.setAccessibleName("Open a workflow file")
        open_btn.setAccessibleDescription("Choose a workflow JSON file to preview. Nothing in it is run.")
        open_btn.clicked.connect(self._open_file)
        layout.addWidget(open_btn)

        self._export_btn = QPushButton("EXPORT THIS WORKFLOW…")
        self._export_btn.setAccessibleName("Export this workflow")
        self._export_btn.setAccessibleDescription(
            "Write the opened workflow to a new file with its digest, so an edit after saving is caught.")
        self._export_btn.setEnabled(False)
        self._export_btn.clicked.connect(self._export)
        layout.addWidget(self._export_btn)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        if path:
            self.load(path)

    # -- reading ------------------------------------------------------------

    def load(self, path) -> dict:
        """Read one file and show it, or say what is wrong with it. Never a blank screen."""
        try:
            self._workflow = workflow_model.load(path)
        except workflow_model.WorkflowError as exc:
            self._workflow = None
            self._name.setText(t("workflow.could_not_open"))
            self._body.setPlainText(str(exc))
            self._note.setText("")
            self._export_btn.setEnabled(False)
            return {"ok": False, "error": str(exc)}
        described = workflow_model.describe(self._workflow)
        self._name.setText(f"{described['name']} — {described['trigger']}")
        lines = list(described["steps"])
        if described["skipped"]:
            lines.append("")
            lines.append(t("workflow.not_taken"))
            lines.extend(described["skipped"])
        if described["actions"]:
            lines.append("")
            lines.append(t("workflow.tools") + ": " + ", ".join(described["actions"]))
        self._body.setPlainText("\n".join(lines))
        note = described["note"]
        if described["skipped"]:
            note += " " + t("workflow.conditions_now")
        self._note.setText(note)
        self._export_btn.setEnabled(True)
        return {"ok": True, "error": "", "steps": len(described["steps"])}

    def _open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("workflow.open_title"), "",
                                              "Workflow (*.json);;All files (*)")
        if path:
            self.load(path)

    def _export(self) -> None:
        if self._workflow is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, t("workflow.export_title"),
                                              f"{self._workflow['id']}.json",
                                              "Workflow (*.json)")
        if not path:
            return
        try:
            written = workflow_model.export(self._workflow, path)
        except (workflow_model.WorkflowError, OSError) as exc:
            self._note.setText(f"{t('workflow.export_failed')}: {exc}")
            return
        self._note.setText(f"{t('workflow.exported')}: {written}")
