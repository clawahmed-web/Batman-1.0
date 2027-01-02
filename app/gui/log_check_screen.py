"""Reading a log file back and naming every line that still carries what it must not.

The rule is in `core.log_guard`: a prompt, a conversation, a memory, a password or a key never
reaches a log, a crash report or analytics. The module can prove it two ways - it cleans every
record on the way out, and `verify` reads a file back and names the lines that are still dirty.

The cleaning was reachable; the proof was not. This screen runs the proof on a file the person
chooses and answers in one of three ways: the file is clean, the file has lines that carry
something they should not, or the file could not be read. It never shows the secret itself - the
checker reports a line number and what kind of thing was found, and the screen prints exactly that.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextOption
from PyQt6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QVBoxLayout)

from core import i18n, log_guard
from core.i18n import t
from gui.bidi import isolate_all


class LogCheckScreen(QDialog):
    """Point at a log file and see whether anything got into it that should not have."""

    #: The box is as tall as what is in it: never a stretch of empty space under two lines, never a
    #: wall of text on a screen that is meant to be read at a glance. Past the top it scrolls.
    MIN_DETAIL = 100
    MAX_DETAIL = 320

    def __init__(self, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("log_check.title"))
        self._rtl = i18n.current() == "ar"
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._rtl
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(620)

        layout = QVBoxLayout(self)

        head = QLabel(t("log_check.head"))
        head.setWordWrap(True)
        layout.addWidget(head)

        row = QHBoxLayout()
        self._choose = QPushButton(t("log_check.choose"))
        self._choose.setAccessibleName(t("log_check.choose_accessible"))
        self._choose.clicked.connect(self._choose_file)
        row.addWidget(self._choose)
        layout.addLayout(row)

        self._verdict = QLabel("")
        self._verdict.setWordWrap(True)
        self._verdict.setAccessibleName(t("log_check.verdict_accessible"))
        layout.addWidget(self._verdict)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMinimumHeight(self.MIN_DETAIL)
        self._detail.setAccessibleName(t("log_check.detail_accessible"))
        # A plain-text box keeps its own direction, so it is told separately from the dialog.
        self._detail.document().setDefaultTextOption(
            QTextOption(Qt.AlignmentFlag.AlignRight if self._rtl else Qt.AlignmentFlag.AlignLeft))
        layout.addWidget(self._detail)

        close_btn = QPushButton(t("log_check.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _choose_file(self) -> dict:
        name, _ = QFileDialog.getOpenFileName(self, t("log_check.choose_dialog"), str(Path.home()),
                                              "Logs (*.log *.jsonl *.json *.txt);;All files (*)")
        if not name:
            return {"ok": False, "cancelled": True}
        return self.check(name)

    def _fit_detail(self) -> None:
        """Give the box the height of its own content, between the two limits.

        The height is counted from the text itself - the font's line height, and how many lines
        each line wraps to - because a plain-text box reports its document size as the box's own
        size, which is the number this is trying to decide.
        """
        width = (self._detail.viewport().width() or self._detail.width()
                 or max(200, self.width() - 40))
        usable = max(60, width - 8)
        metrics = self._detail.fontMetrics()
        text = self._detail.toPlainText()
        rows = 0
        for line in (text.splitlines() or [""]):
            rows += 1 + metrics.horizontalAdvance(line) // usable
        margin = int(self._detail.document().documentMargin())
        wanted = rows * metrics.lineSpacing() + 2 * margin + 8
        height = max(self.MIN_DETAIL, min(wanted, self.MAX_DETAIL))
        if self._detail.height() != height:
            self._detail.setFixedHeight(height)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_detail()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._fit_detail()

    @staticmethod
    def _why(item: dict) -> str:
        """Why this line is dirty: the guard's key when it has one, its own sentence otherwise."""
        key = item.get("why_key")
        if key:
            return t(key, **isolate_all(item.get("why_values")))
        return str(item.get("why") or "")

    def check(self, path) -> dict:
        """Run the checker and say which of the three answers this is."""
        try:
            problems = log_guard.verify(path)
        except log_guard.LogGuardError as exc:
            self._verdict.setText(t(exc.key, **exc.values) if getattr(exc, "key", None)
                                  else t("log_check.cannot", error=exc))
            self._detail.clear()
            self._fit_detail()
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._verdict.setText(t(exc.key, **exc.values) if getattr(exc, "key", None)
                                  else t("log_check.cannot", error=exc))
            self._detail.clear()
            self._fit_detail()
            return {"ok": False, "error": str(exc)}

        if not problems:
            self._verdict.setText(t("log_check.clean"))
            self._detail.clear()
            self._fit_detail()
            return {"ok": True, "problems": []}

        self._verdict.setText(t("log_check.dirty", count=len(problems)))
        self._detail.setPlainText("\n".join(
            t("log_check.dirty_line", line=item["line"], why=self._why(item)) for item in problems))
        self._fit_detail()
        return {"ok": False, "problems": problems}

    def verdict(self) -> str:
        return self._verdict.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
