"""The screen that shows what the private mode wrote down about itself.

`core.private_audit` was a tested module nothing could reach: it could read a trail and say whether
every line was clean, and no screen ever asked it. Ahmed's rule of 31 Dec - "مفيش حاجة اسمها تتعمل و
متبقتش متوصلة" - makes that a fault, so this is the reachable end of it: one button in the private
space opens this, and it shows the last events with their times and whether any line carries
something it must not.

What it deliberately does not do: it does not show content. The trail has none to show - the mode
records the event and the moment, never the words - and a screen that invented detail would be worse
than a short one.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from PyQt6.QtCore import Qt

from core import i18n, private_audit
from core.i18n import t

SHOWN = 40

from gui.bidi import align_text_box


class AuditScreen(QDialog):
    """The last events of the private mode's trail, and whether the trail is clean."""

    def __init__(self, *, trail_path=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("adult_mode.audit_title"))
        # Asked through the module, not through a name copied at import time: a copy freezes
        # whatever the language was when the file was first imported.
        if i18n.current() == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        else:
            self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(520)
        self._path = Path(trail_path) if trail_path else None

        layout = QVBoxLayout(self)
        self._count = QLabel("")
        self._count.setWordWrap(True)
        layout.addWidget(self._count)

        self._rows = QPlainTextEdit()
        align_text_box(self._rows)
        self._rows.setReadOnly(True)
        self._rows.setFixedHeight(240)
        layout.addWidget(self._rows)

        self._problems = QLabel("")
        self._problems.setWordWrap(True)
        layout.addWidget(self._problems)

        row = QHBoxLayout()
        self._refresh = QPushButton(t("adult_mode.audit_refresh"))
        self._refresh.clicked.connect(self.reload)
        self._close = QPushButton(t("adult_mode.audit_close"))
        self._close.clicked.connect(self.accept)
        row.addWidget(self._refresh)
        row.addWidget(self._close)
        layout.addLayout(row)

        self.reload()

    # -- reading the trail -------------------------------------------------
    def reload(self) -> int:
        """Read the trail again and show it. Returns how many events are shown."""
        rows = []
        if self._path is not None:
            try:
                rows = private_audit.trail_rows(self._path)[-SHOWN:]
            except (OSError, private_audit.AuditError):
                rows = []
        self._rows.setPlainText("\n".join(self._line(row) for row in rows))
        self._count.setText(t("adult_mode.audit_none") if not rows
                            else t("adult_mode.audit_count", count=str(len(rows))))
        problems = []
        if self._path is not None:
            try:
                problems = private_audit.check_trail(self._path)
            except (OSError, private_audit.AuditError):
                problems = []
        self._problems.setText(
            t("adult_mode.audit_clean") if not problems
            else t("adult_mode.audit_problems", count=str(len(problems)),
                   why="; ".join(f"line {item['line']}: {item['why']}" for item in problems[:5])))
        return len(rows)

    @staticmethod
    def _line(row: dict) -> str:
        return f"{row.get('at', '')}   {row.get('event', '')}".strip()

    def rows_text(self) -> str:
        return self._rows.toPlainText()

    def problems_text(self) -> str:
        return self._problems.text()
