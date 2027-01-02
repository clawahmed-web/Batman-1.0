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

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QFileDialog, QLabel, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from core import i18n, workflow_model
from core.i18n import t
from gui.bidi import align_text_box, isolate


class WorkflowScreen(QDialog):
    """One workflow, step by step, and no pretence that it runs."""

    def __init__(self, path: str = "", parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("workflow.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(560)
        self._workflow = None

        layout = QVBoxLayout(self)
        self._name = QLabel("")
        self._name.setWordWrap(True)
        layout.addWidget(self._name)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName(t("workflow.steps_name"))
        self._body.setAccessibleDescription(t("workflow.steps_description"))
        self._body.setMinimumHeight(240)
        align_text_box(self._body)
        layout.addWidget(self._body)

        self._note = QLabel("")
        self._note.setWordWrap(True)
        layout.addWidget(self._note)

        open_btn = QPushButton(t("workflow.open_button"))
        open_btn.setAccessibleName(t("workflow.open_name"))
        open_btn.setAccessibleDescription(t("workflow.open_description"))
        open_btn.clicked.connect(self._open_file)
        layout.addWidget(open_btn)

        self._export_btn = QPushButton(t("workflow.export_button"))
        self._export_btn.setAccessibleName(t("workflow.export_name"))
        self._export_btn.setAccessibleDescription(t("workflow.export_description"))
        self._export_btn.setEnabled(False)
        self._export_btn.clicked.connect(self._export)
        layout.addWidget(self._export_btn)

        close_btn = QPushButton(t("workflow.close"))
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
            self._body.setPlainText(isolate(str(exc)))
            self._note.setText("")
            self._export_btn.setEnabled(False)
            return {"ok": False, "error": str(exc)}
        described = workflow_model.describe(self._workflow)
        self._name.setText(t("workflow.heading", name=isolate(described["name"]),
                             trigger=isolate(described["trigger"])))
        lines = list(described["steps"])
        if described["skipped"]:
            lines.append("")
            lines.append(t("workflow.not_taken"))
            lines.extend(described["skipped"])
        if described["actions"]:
            lines.append("")
            lines.append(t("workflow.tools") + ": " + isolate(", ".join(described["actions"])))
        self._body.setPlainText("\n".join(lines))
        #: The model's one fixed note is a sentence a person reads, so it is said in their language;
        #: the step lines are the model's own descriptions and stay as it writes them.
        note = t("workflow.nothing_runs") if described["note"] == workflow_model.NOTHING_RUNS \
            else described["note"]
        if described["skipped"]:
            note += " " + t("workflow.conditions_now")
        self._note.setText(note)
        self._export_btn.setEnabled(True)
        return {"ok": True, "error": "", "steps": len(described["steps"])}

    def _open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("workflow.open_title"), "",
                                              t("workflow.filter_files"))
        if path:
            self.load(path)

    def _export(self) -> None:
        if self._workflow is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, t("workflow.export_title"),
                                              f"{self._workflow['id']}.json",
                                              t("workflow.filter_save"))
        if not path:
            return
        try:
            written = workflow_model.export(self._workflow, path)
        except (workflow_model.WorkflowError, OSError) as exc:
            self._note.setText(t("workflow.export_failed") + ": " + isolate(str(exc)))
            return
        self._note.setText(t("workflow.exported") + ": " + isolate(written))
