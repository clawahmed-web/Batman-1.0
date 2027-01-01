"""Checking the assistant's last answer against what the person said it must do.

`core.quality_eval` could score an answer against a case and name what was missing or said that should
not be; nothing ever asked it. Ahmed's rule of 31 Dec makes that a fault, so this is its reachable end:
SETUP > CHECK THE LAST ANSWER scores the last reply in the conversation against the cases the person
keeps in `quality_cases.json`.

It does not invent a case. With no cases file the screen says so and shows the shape the file takes,
because a score against a case nobody wrote measures nothing.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from core import quality_eval
from core.i18n import t


class QualityScreen(QDialog):
    """One answer, one case, and what the case says about the answer."""

    def __init__(self, *, cases_path=None, answer: str = "", parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("quality.title"))
        self.setMinimumWidth(560)
        self._path = Path(cases_path) if cases_path else None
        self._answer = str(answer or "")
        self._cases = []
        self._score = None

        layout = QVBoxLayout(self)
        self._headline = QLabel("")
        self._headline.setWordWrap(True)
        layout.addWidget(self._headline)

        self._picker = QComboBox()
        layout.addWidget(self._picker)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(180)
        layout.addWidget(self._detail)

        row = QHBoxLayout()
        self._check = QPushButton(t("quality.check"))
        self._check.clicked.connect(self.check)
        self._reload = QPushButton(t("quality.reload"))
        self._reload.clicked.connect(self.load)
        self._close = QPushButton(t("quality.close"))
        self._close.clicked.connect(self.accept)
        for button in (self._check, self._reload, self._close):
            row.addWidget(button)
        layout.addLayout(row)

        self.load()

    # -- the cases ---------------------------------------------------------
    def load(self) -> int:
        """Read the cases file again and fill the picker. Returns how many cases there are."""
        self._picker.clear()
        self._cases = []
        if self._path is None:
            self._headline.setText(t("quality.no_path"))
            return 0
        try:
            self._cases = quality_eval.load_cases(self._path)
        except quality_eval.QualityError as exc:
            self._headline.setText(f"{t('quality.bad_file')}: {exc}")
            return 0
        if not self._cases:
            self._headline.setText(t("quality.no_cases", path=str(self._path)))
            return 0
        for case in self._cases:
            self._picker.addItem(case.name)
        self._headline.setText(t("quality.found", count=str(len(self._cases))))
        return len(self._cases)

    # -- the check ---------------------------------------------------------
    def check(self):
        """Score the answer against the chosen case, and say what it missed or should not have said."""
        if not self._cases or self._picker.currentIndex() < 0:
            return None
        case = self._cases[self._picker.currentIndex()]
        try:
            scored = quality_eval.score(case, self._answer)
        except quality_eval.QualityError as exc:
            self._detail.setPlainText(str(exc))
            return None
        self._score = scored
        passed = scored.passed(case.threshold)
        lines = [t("quality.passed") if passed else t("quality.failed"),
                 t("quality.score_line", score=f"{scored.score:.0%}",
                   threshold=f"{case.threshold:.0%}")]
        if not scored.answered:
            lines.append(t("quality.no_answer"))
        if scored.missing:
            lines.append(t("quality.missing") + ": " + " | ".join(scored.missing))
        if scored.said_forbidden:
            lines.append(t("quality.forbidden") + ": " + " | ".join(scored.said_forbidden))
        self._detail.setPlainText("\n".join(lines))
        return scored

    def score(self):
        return self._score

    def headline(self) -> str:
        return self._headline.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
