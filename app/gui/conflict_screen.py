"""Where the interface shows two instructions that tell the assistant opposite things.

`core.conflict_manager` could find a contradictory pair and say why, and nothing ever asked it. Ahmed's
rule of 31 Dec - nothing counts as done until the interface reaches it - makes that a fault, so this
screen is its reachable end: SETUP > CHECK MY INSTRUCTIONS reads the active assistant's instructions,
finds pairs that contradict, and shows them as a question for the person rather than choosing for
them.

The reading of "contradicts" lives in the core module and is a heuristic on purpose: a pair it misses
is a pair the app does not report, never a pair it resolves the wrong way.
"""
from __future__ import annotations

import re

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from core import conflict_manager, i18n
from core.i18n import t


def instruction_lines(text: str) -> list:
    """The instructions inside one block of persona text, one per line or sentence."""
    lines = []
    for raw in str(text or "").splitlines():
        for piece in re.split(r"(?<=[.!?؟])\s+", raw):
            piece = piece.strip(" -•\t")
            if piece:
                lines.append(piece)
    return lines


def conflicts_for(profiles) -> list:
    """[(assistant name, left, right)] for every pair that contradicts, across the given profiles."""
    found = []
    for profile in profiles or ():
        try:
            from core.assistant_profiles import resolve_profile_persona
            text = resolve_profile_persona(profile)
        except Exception:                                # noqa: BLE001 — a broken profile is not a crash
            try:
                text = getattr(profile, "persona", "")
            except Exception:                            # noqa: BLE001 — not even the fallback reads
                text = ""
        name = getattr(profile, "display_name", "") or getattr(profile, "id", "")
        for left, right in conflict_manager.instructions_conflict(instruction_lines(text)):
            found.append((name, left, right))
    return found


class ConflictScreen(QDialog):
    """The contradictions in what the assistants were told, as a question, not a verdict."""

    def __init__(self, *, profiles=(), parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("conflicts.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)

        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._rows = QPlainTextEdit()
        self._rows.setReadOnly(True)
        if i18n.current() == "ar":
            # A row starts with the assistant's name, which is Latin, so Qt lays the whole line
            # out left to right - the Arabic sentence around it then reads backwards. The text
            # area's direction alone does not move a plain-text paragraph, so the document's own
            # default alignment is set too.
            self._rows.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            option = self._rows.document().defaultTextOption()
            option.setAlignment(Qt.AlignmentFlag.AlignRight)
            # The row begins with the assistant's Latin name, so the paragraph stays left to
            # right and only its alignment moves: forcing the paragraph itself right to left
            # reverses the two quotes.
            option.setTextDirection(Qt.LayoutDirection.LeftToRight)
            self._rows.document().setDefaultTextOption(option)
        self._fixed_height = 220
        self._rows.setFixedHeight(self._fixed_height)
        layout.addWidget(self._rows)

        row = QHBoxLayout()
        self._refresh = QPushButton(t("conflicts.refresh"))
        self._refresh.clicked.connect(self.reload)
        self._close = QPushButton(t("conflicts.close"))
        self._close.clicked.connect(self.accept)
        row.addWidget(self._refresh)
        row.addWidget(self._close)
        layout.addLayout(row)

        self._profiles = list(profiles or ())
        self.reload()

    def reload(self) -> int:
        """Look again. Returns how many contradictions are on screen."""
        found = conflicts_for(self._profiles)
        self._rows.setPlainText("\n\n".join(
            t("conflicts.row", assistant=name, left=left, right=right)
            for name, left, right in found))
        self._summary.setText(t("conflicts.none") if not found
                              else t("conflicts.count", count=str(len(found))))
        return len(found)

    def rows_text(self) -> str:
        return self._rows.toPlainText()

    def summary_text(self) -> str:
        return self._summary.text()
