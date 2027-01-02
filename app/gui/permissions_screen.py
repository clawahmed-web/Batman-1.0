"""What each assistant has been allowed to touch, and taking it back.

`core.resource_capabilities` keeps exact-resource grants: a file an assistant may read, a folder it
may list, a link it may open. Persistent grants are read-only by design, and a one-operation
approval is consumed by the next use. The manager could list and revoke them and no screen showed
either, so a person could grant something and never see it again.

This screen shows every grant, in the terms it was granted in, and lets one be taken back. It cannot
give a grant: granting is the answer to a request the assistant made, and it belongs on the screen
that shows the request.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextOption
from PyQt6.QtWidgets import (QDialog, QLabel, QListWidget, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from core import i18n, resource_capabilities
from gui.theme import C
from core.i18n import lookup, t


#: LEFT-TO-RIGHT ISOLATE and POP DIRECTIONAL ISOLATE: a Latin value inside an Arabic line.
_LRI, _PDI = "\u2066", "\u2069"


def _isolated(value: str) -> str:
    """A Latin value kept together, so it stays where it belongs inside a right-to-left line.

    Only in a right-to-left language: in English the marks would be invisible characters nobody
    asked for, sitting in the middle of a sentence.
    """
    if i18n.current() != "ar":
        return str(value)
    return f"{_LRI}{value}{_PDI}"


def _label(kind: str, value: str) -> str:
    """The stored type or operation, in the user's language when the table knows it."""
    return lookup(f"permissions.{kind}.{value}") or value


class PermissionsScreen(QDialog):
    """Every standing grant, and a way to revoke one."""

    #: The list is as tall as the grants in it, the way the other screens' boxes are: three grants
    #: do not leave half a window of empty space, and a long list stops at the ceiling and scrolls.
    MIN_LIST = 60
    MAX_LIST = 320
    #: The answer box fits its own line or two, so it does not sit mostly empty under the text.
    MIN_ANSWER = 44
    MAX_ANSWER = 200

    def __init__(self, manager=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("permissions.title"))
        self._rtl = i18n.current() == "ar"
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._rtl
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(640)
        if manager is None:
            from core.paths import config_dir
            manager = resource_capabilities.ResourceCapabilityManager(
                Path(config_dir()) / "resource_capabilities.json")
        self.manager = manager
        self._grants: list[dict] = []

        layout = QVBoxLayout(self)
        head = QLabel(t("permissions.head"))
        head.setWordWrap(True)
        layout.addWidget(head)

        self._list = QListWidget()
        self._list.setAccessibleName(t("permissions.list_accessible"))
        layout.addWidget(self._list, 1)

        self._revoke = QPushButton(t("permissions.revoke"))
        self._revoke.setObjectName("danger")
        # Two actions, two weights: taking a grant back is the one act on this screen and it is the
        # only red thing in it; closing the window is not an act at all and stays quiet.
        self._revoke.setStyleSheet(
            f"QPushButton {{ color: {C.RED}; border: 1px solid {C.RED}; background: transparent;"
            f" font-weight: 600; }}"
            f"QPushButton:hover {{ background: {C.RED}; color: {C.WHITE}; }}"
            f"QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}")
        self._revoke.setAccessibleName(t("permissions.revoke_accessible"))
        self._revoke.setAccessibleDescription(t("permissions.revoke_description"))
        self._revoke.clicked.connect(self.revoke_selected)
        layout.addWidget(self._revoke)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(self.MIN_ANSWER)
        self._detail.setAccessibleName(t("permissions.detail_accessible"))
        # A plain-text box keeps its own direction, so it is told separately from the dialog.
        self._detail.document().setDefaultTextOption(
            QTextOption(Qt.AlignmentFlag.AlignRight if self._rtl else Qt.AlignmentFlag.AlignLeft))
        layout.addWidget(self._detail)

        close_btn = QPushButton(t("permissions.close"))
        close_btn.setObjectName("quiet")
        close_btn.setStyleSheet(
            f"QPushButton {{ color: {C.TEXT_DIM}; border: 1px solid {C.BORDER};"
            f" background: transparent; }}"
            f"QPushButton:hover {{ color: {C.TEXT}; border-color: {C.TEXT_DIM}; }}")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def _fit_list(self) -> None:
        """Give the list the height of its own rows, between the two limits."""
        rows = self._list.count()
        row = self._list.sizeHintForRow(0) if rows else self.fontMetrics().lineSpacing() + 8
        wanted = max(rows, 1) * max(row, 20) + 2 * self._list.frameWidth() + 6
        height = max(self.MIN_LIST, min(wanted, self.MAX_LIST))
        if self._list.height() != height:
            self._list.setFixedHeight(height)

    def _fit_answer(self) -> None:
        """Give the answer box the height of its own text, between the two limits."""
        width = (self._detail.viewport().width() or self._detail.width()
                 or max(200, self.width() - 40))
        usable = max(60, width - 8)
        metrics = self._detail.fontMetrics()
        rows = 0
        for line in (self._detail.toPlainText().splitlines() or [""]):
            rows += 1 + metrics.horizontalAdvance(line) // usable
        margin = int(self._detail.document().documentMargin())
        wanted = rows * metrics.lineSpacing() + 2 * margin + 6
        height = max(self.MIN_ANSWER, min(wanted, self.MAX_ANSWER))
        if self._detail.height() != height:
            self._detail.setFixedHeight(height)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_list()
        self._fit_answer()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._fit_list()
        self._fit_answer()

    def refresh(self) -> int:
        """Read the grants again and fill the list."""
        self._list.clear()
        self._fit_list()
        try:
            self._grants = list(self.manager.list_grants())
        except Exception as exc:                       # noqa: BLE001 — the screen says why
            self._grants = []
            self._detail.setPlainText(t("permissions.unreadable", error=_isolated(exc)))
            self._fit_answer()
            self._fit_list()
            return 0
        if not self._grants:
            self._list.addItem(t("permissions.none"))
            self._revoke.setEnabled(False)
            self._fit_list()
            return 0
        self._revoke.setEnabled(True)
        for grant in self._grants:
            # The profile and the path are Latin runs inside an Arabic line. Each is isolated, so
            # the separators stay between the fields instead of drifting to the end of the line.
            profile = _isolated(grant["profile"])
            resource = _isolated(grant["resource_id"])
            self._list.addItem(f"{profile} · {_label('type', grant['resource_type'])} · "
                               f"{_label('op', grant['operation'])} · {resource}")
        self._fit_list()
        return len(self._grants)

    def revoke_selected(self) -> dict:
        """Take back the selected grant, and say what was taken back."""
        index = self._list.currentRow()
        if index < 0 or index >= len(self._grants):
            self._detail.setPlainText(t("permissions.pick_first"))
            self._fit_answer()
            return {"ok": False, "error": "nothing selected"}
        grant = self._grants[index]
        try:
            revoked = self.manager.revoke(grant["profile"], grant["resource_type"],
                                          grant["operation"], grant["resource_id"])
        except Exception as exc:                       # noqa: BLE001 — the screen says why
            self._detail.setPlainText(t("permissions.not_revoked", error=_isolated(exc)))
            self._fit_answer()
            return {"ok": False, "error": str(exc)}
        self.refresh()
        if not revoked:
            self._detail.setPlainText(t("permissions.already_gone"))
            self._fit_answer()
            return {"ok": False, "error": "already gone"}
        self._detail.setPlainText(t("permissions.revoked",
                                    operation=_label("op", grant["operation"]),
                                    resource=_isolated(grant["resource_id"]),
                                    profile=_isolated(grant["profile"])))
        self._fit_answer()
        return {"ok": True, "grant": grant}

    def grants(self) -> list[dict]:
        return list(self._grants)

    def detail(self) -> str:
        return self._detail.toPlainText()
