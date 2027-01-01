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
