"""Folding a long conversation without losing what it settled.

`core.history_compress` could fold a history and refused to drop a canon fact without a source turn;
nothing in the interface ever asked it. Ahmed's rule of 31 Dec makes that a fault, so this screen is
its reachable end: SETUP > COMPRESS THIS CONVERSATION takes the conversation the app is actually
holding, shows exactly what a fold would do, and writes the archive before anything is summarised.

Three things it refuses to do:
* invent a fact the conversation never recorded as canon - with no canon, no fact is carried;
* write a summary before the turns are safely in an archive file;
* summarise a conversation that is short enough to keep as it is, because folding it would lose the
  words for nothing.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from PyQt6.QtCore import Qt

from core import history_compress, i18n
from core.i18n import t

KEEP_RECENT = 10

from gui.bidi import align_text_box


class CompressScreen(QDialog):
    """What a fold would keep, what it would shorten, and the archive it writes first."""

    def __init__(self, *, messages=(), archive_path=None, on_summary=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("compress.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(560)
        self._messages = list(messages or ())
        self._archive_path = Path(archive_path) if archive_path else None
        self._on_summary = on_summary
        self._summary = None

        layout = QVBoxLayout(self)
        self._headline = QLabel("")
        self._headline.setWordWrap(True)
        layout.addWidget(self._headline)

        self._detail = QPlainTextEdit()
        align_text_box(self._detail)
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(220)
        layout.addWidget(self._detail)

        row = QHBoxLayout()
        self._preview = QPushButton(t("compress.preview"))
        self._preview.clicked.connect(self.preview)
        self._fold = QPushButton(t("compress.do"))
        self._fold.clicked.connect(self.fold)
        self._close = QPushButton(t("compress.close"))
        self._close.clicked.connect(self.accept)
        for button in (self._preview, self._fold, self._close):
            row.addWidget(button)
        layout.addLayout(row)

        self.preview()

    # -- what would happen --------------------------------------------------
    def turns(self):
        return history_compress.turns_from_messages(self._messages)

    def preview(self) -> str:
        """Say what a fold would do, without doing it."""
        turns = self.turns()
        if len(turns) <= KEEP_RECENT:
            self._headline.setText(t("compress.short", count=str(len(turns)),
                                                       keep=str(KEEP_RECENT)))
            self._detail.setPlainText("")
            self._fold.setEnabled(False)
            return ""
        self._fold.setEnabled(True)
        self._headline.setText(t("compress.would", count=str(len(turns)),
                                                   keep=str(KEEP_RECENT),
                                                   fold=str(len(turns) - KEEP_RECENT)))
        self._detail.setPlainText("\n".join(
            f"{index + 1}. [{turn.speaker}] {turn.text[:120]}"
            for index, turn in enumerate(turns[: len(turns) - KEEP_RECENT])))
        return self._headline.text()

    def fold(self):
        """Fold it: the archive is written by the module before the summary exists."""
        turns = self.turns()
        if len(turns) <= KEEP_RECENT:
            return None
        summary = history_compress.compress(
            turns, canon={}, keep_recent=KEEP_RECENT, archive_path=self._archive_path)
        self._summary = summary
        prose = " ".join(entry["text"] for entry in summary.folded)
        self._detail.setPlainText(
            f"{t('compress.kept', count=str(len(summary.kept)))}"
            f"\n{t('compress.archive', path=summary.archive or t('compress.no_archive'))}"
            f"\n\n{prose}")
        self._headline.setText(t("compress.done"))
        if self._on_summary is not None and prose:
            try:
                self._on_summary(prose)
            except Exception as exc:                     # noqa: BLE001 — the fold still happened
                self._detail.appendPlainText(f"\n{t('compress.summary_failed')}: {exc}")
        return summary

    def summary(self):
        return self._summary

    def headline(self) -> str:
        return self._headline.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
