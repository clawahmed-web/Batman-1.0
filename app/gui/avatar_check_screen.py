"""Checking an avatar file before trusting it: what it is, and everything wrong with it.

`core.avatar_export` writes a GLB and reads one back with `check_avatar`, which names what a rig
would miss - a bad magic, a truncated file, a mesh with no positions, a skin whose joints are not
nodes. Nothing in the interface could reach it, so a model could be imported and never checked.

This screen points the checker at a file the person chooses and answers with the file's shape and
the list of what is wrong, or the one line that says nothing is. It only reads.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextOption
from PyQt6.QtWidgets import (QDialog, QFileDialog, QLabel, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from core import avatar_export, i18n
from core.i18n import t
from gui.bidi import isolate, isolate_all


class AvatarCheckScreen(QDialog):
    """An avatar file, checked, before anything is built on it."""

    #: The list is as tall as what is in it, the same way the log-check screen's is: never a stretch
    #: of empty space under two lines, never a wall of text. Past the top it scrolls.
    MIN_DETAIL = 100
    MAX_DETAIL = 320

    def __init__(self, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("avatar.title"))
        self._rtl = i18n.current() == "ar"
        # In Arabic the line starts at the right, so the dash needs a right-to-left mark of its own
        # to sit there; in English it is just a dash.
        self._bullet = "\u200f- " if self._rtl else "- "
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._rtl
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(640)

        layout = QVBoxLayout(self)

        head = QLabel(t("avatar.head"))
        head.setWordWrap(True)
        layout.addWidget(head)

        self._choose = QPushButton(t("avatar.choose"))
        self._choose.setAccessibleName(t("avatar.choose_accessible"))
        self._choose.setAccessibleDescription(t("avatar.choose_description"))
        self._choose.clicked.connect(self._choose_file)
        layout.addWidget(self._choose)

        self._verdict = QLabel("")
        self._verdict.setWordWrap(True)
        self._verdict.setAccessibleName(t("avatar.verdict_accessible"))
        layout.addWidget(self._verdict)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMinimumHeight(self.MIN_DETAIL)
        self._detail.setAccessibleName(t("avatar.detail_accessible"))
        # A plain-text box keeps its own direction, so it is told separately from the dialog.
        self._detail.document().setDefaultTextOption(
            QTextOption(Qt.AlignmentFlag.AlignRight if self._rtl else Qt.AlignmentFlag.AlignLeft))
        layout.addWidget(self._detail)

        close_btn = QPushButton(t("avatar.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _fit_detail(self) -> None:
        """Give the list the height of its own content, between the two limits."""
        width = (self._detail.viewport().width() or self._detail.width()
                 or max(200, self.width() - 40))
        usable = max(60, width - 8)
        metrics = self._detail.fontMetrics()
        rows = 0
        for line in (self._detail.toPlainText().splitlines() or [""]):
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

    def _choose_file(self) -> dict:
        name, _ = QFileDialog.getOpenFileName(self, t("avatar.choose_dialog"), str(Path.home()),
                                              "Avatars (*.vrm *.glb *.gltf);;All files (*)")
        if not name:
            return {"ok": False, "cancelled": True}
        return self.check(name)

    def check(self, path) -> dict:
        """Read one file and say what it is and what is wrong with it."""
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            self._verdict.setText(t("avatar.cannot_read", error=exc))
            self._detail.clear()
            self._fit_detail()
            return {"ok": False, "error": str(exc)}

        problems = avatar_export.check_avatar_detailed(data)
        size = len(data)
        if problems:
            self._verdict.setText(t("avatar.wrong", size=size, count=len(problems)))
            self._detail.setPlainText("\n".join(
                self._bullet + t(item["key"], **isolate_all(item["values"])) for item in problems))
            self._fit_detail()
            return {"ok": False, "problems": problems, "bytes": size}

        self._verdict.setText(t("avatar.nothing_wrong", size=size))
        self._detail.clear()
        self._fit_detail()
        return {"ok": True, "problems": [], "bytes": size}

    def verdict(self) -> str:
        return self._verdict.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
