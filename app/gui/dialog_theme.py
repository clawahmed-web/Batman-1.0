"""One dark sheet for the screens that are separate windows, so they look like the app.

The HUD is dark and gold; the screens opened from SETUP were plain Qt dialogs, so they came out
white with the system font - which reads as a different program, or as something broken. This is
the sheet they all wear: the palette's own hex values, so gui.theme.retheme_all_widgets rewrites
them live when the accent changes, exactly like the corner window.

Design only: no screen's behaviour changes because of this file.
"""
from __future__ import annotations

from gui.theme import C


def dark_sheet() -> str:
    """The stylesheet every separate screen applies to itself."""
    return (
        f"QDialog {{ background: {C.BG}; }}"
        f"QWidget {{ color: {C.TEXT}; }}"
        f"QLabel {{ color: {C.TEXT}; background: transparent; }}"
        f"QPushButton {{ color: {C.TEXT}; background: {C.PRI_GHO};"
        f" border: 1px solid {C.PRI}; border-radius: 3px; padding: 5px 12px; }}"
        f"QPushButton:hover {{ background: {C.PRI_DIM}; color: {C.WHITE}; }}"
        f"QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER};"
        f" background: transparent; }}"
        f"QPlainTextEdit, QTextEdit {{ color: {C.TEXT}; background: {C.PANEL};"
        f" border: 1px solid {C.BORDER_A}; selection-background-color: {C.PRI_DIM}; }}"
        f"QLineEdit {{ color: {C.TEXT}; background: {C.PANEL};"
        f" border: 1px solid {C.BORDER_A}; padding: 3px 6px; }}"
        f"QLineEdit:focus {{ border: 1px solid {C.PRI}; }}"
        f"QComboBox {{ color: {C.TEXT}; background: {C.PANEL};"
        f" border: 1px solid {C.BORDER_A}; padding: 3px 6px; }}"
        f"QComboBox QAbstractItemView {{ color: {C.TEXT}; background: {C.PANEL};"
        f" selection-background-color: {C.PRI_DIM}; }}"
        f"QListWidget {{ color: {C.TEXT}; background: {C.PANEL};"
        f" border: 1px solid {C.BORDER_A}; }}"
        f"QListWidget::item:selected {{ background: {C.PRI_DIM}; color: {C.WHITE}; }}"
        f"QScrollArea {{ border: 1px solid {C.BORDER_A}; background: {C.PANEL}; }}"
        f"QCheckBox {{ color: {C.TEXT}; background: transparent; }}"
    )


def fit_wrapped_text(label, width=None):
    """Give a wrapped label the height its own words need at the width it will get.

    A word-wrapped QLabel inside a dialog that is sized before the width is known asks for a
    single line's height and is then clipped - the last line is cut off, which reads as a
    broken screen. Measuring the text here, at the width the label will really have, is what
    stops that. Returns the label so a caller can chain it.
    """
    from PyQt6.QtCore import QRect, Qt

    label.setWordWrap(True)
    span = int(width or label.width() or 0)
    if span <= 0:
        span = max(1, label.sizeHint().width())
    needed = label.fontMetrics().boundingRect(
        QRect(0, 0, span, 100_000), Qt.TextFlag.TextWordWrap, label.text() or "")
    label.setMinimumHeight(needed.height() + 2)
    return label
