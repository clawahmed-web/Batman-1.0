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
from core.i18n import lookup, t


def _label(kind: str, value: str) -> str:
    """The stored type or operation, in the user's language when the table knows it."""
    return lookup(f"permissions.{kind}.{value}") or value


class PermissionsScreen(QDialog):
    """Every standing grant, and a way to revoke one."""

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
        self._revoke.setAccessibleName(t("permissions.revoke_accessible"))
        self._revoke.setAccessibleDescription(t("permissions.revoke_description"))
        self._revoke.clicked.connect(self.revoke_selected)
        layout.addWidget(self._revoke)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(90)
        self._detail.setAccessibleName(t("permissions.detail_accessible"))
        # A plain-text box keeps its own direction, so it is told separately from the dialog.
        self._detail.document().setDefaultTextOption(
            QTextOption(Qt.AlignmentFlag.AlignRight if self._rtl else Qt.AlignmentFlag.AlignLeft))
        layout.addWidget(self._detail)

        close_btn = QPushButton(t("permissions.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def refresh(self) -> int:
        """Read the grants again and fill the list."""
        self._list.clear()
        try:
            self._grants = list(self.manager.list_grants())
        except Exception as exc:                       # noqa: BLE001 — the screen says why
            self._grants = []
            self._detail.setPlainText(t("permissions.unreadable", error=exc))
            return 0
        if not self._grants:
            self._list.addItem(t("permissions.none"))
            self._revoke.setEnabled(False)
            return 0
        self._revoke.setEnabled(True)
        for grant in self._grants:
            self._list.addItem(f"{grant['profile']} · "
                               f"{_label('type', grant['resource_type'])} · "
                               f"{_label('op', grant['operation'])} · {grant['resource_id']}")
        return len(self._grants)

    def revoke_selected(self) -> dict:
        """Take back the selected grant, and say what was taken back."""
        index = self._list.currentRow()
        if index < 0 or index >= len(self._grants):
            self._detail.setPlainText(t("permissions.pick_first"))
            return {"ok": False, "error": "nothing selected"}
        grant = self._grants[index]
        try:
            revoked = self.manager.revoke(grant["profile"], grant["resource_type"],
                                          grant["operation"], grant["resource_id"])
        except Exception as exc:                       # noqa: BLE001 — the screen says why
            self._detail.setPlainText(t("permissions.not_revoked", error=exc))
            return {"ok": False, "error": str(exc)}
        self.refresh()
        if not revoked:
            self._detail.setPlainText(t("permissions.already_gone"))
            return {"ok": False, "error": "already gone"}
        self._detail.setPlainText(t("permissions.revoked",
                                    operation=_label("op", grant["operation"]),
                                    resource=grant["resource_id"], profile=grant["profile"]))
        return {"ok": True, "grant": grant}

    def grants(self) -> list[dict]:
        return list(self._grants)

    def detail(self) -> str:
        return self._detail.toPlainText()
