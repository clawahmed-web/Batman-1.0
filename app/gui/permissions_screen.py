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

from PyQt6.QtWidgets import (QDialog, QLabel, QListWidget, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from core import resource_capabilities


class PermissionsScreen(QDialog):
    """Every standing grant, and a way to revoke one."""

    def __init__(self, manager=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("WHAT MAY BE TOUCHED")
        self.setMinimumWidth(640)
        if manager is None:
            from core.paths import config_dir
            manager = resource_capabilities.ResourceCapabilityManager(
                Path(config_dir()) / "resource_capabilities.json")
        self.manager = manager
        self._grants: list[dict] = []

        layout = QVBoxLayout(self)
        head = QLabel("Standing grants, one resource at a time. A grant here is read-only and "
                      "exact: it names one file or one folder. A one-operation approval is not "
                      "kept - it is used once and gone. Revoking takes effect immediately and "
                      "gives nothing back.")
        head.setWordWrap(True)
        layout.addWidget(head)

        self._list = QListWidget()
        self._list.setAccessibleName("Standing resource grants")
        layout.addWidget(self._list, 1)

        self._revoke = QPushButton("REVOKE THE SELECTED GRANT")
        self._revoke.setAccessibleName("Revoke the selected grant")
        self._revoke.setAccessibleDescription(
            "Remove this grant. The assistant has to ask again before it touches this resource.")
        self._revoke.clicked.connect(self.revoke_selected)
        layout.addWidget(self._revoke)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(90)
        self._detail.setAccessibleName("What the revoke answered")
        layout.addWidget(self._detail)

        close_btn = QPushButton("CLOSE")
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
            self._detail.setPlainText(f"the grants cannot be read: {exc}")
            return 0
        if not self._grants:
            self._list.addItem("Nothing has been granted. Every resource starts refused.")
            self._revoke.setEnabled(False)
            return 0
        self._revoke.setEnabled(True)
        for grant in self._grants:
            self._list.addItem(f"{grant['profile']} · {grant['resource_type']} · "
                               f"{grant['operation']} · {grant['resource_id']}")
        return len(self._grants)

    def revoke_selected(self) -> dict:
        """Take back the selected grant, and say what was taken back."""
        index = self._list.currentRow()
        if index < 0 or index >= len(self._grants):
            self._detail.setPlainText("Pick a grant first.")
            return {"ok": False, "error": "nothing selected"}
        grant = self._grants[index]
        try:
            revoked = self.manager.revoke(grant["profile"], grant["resource_type"],
                                          grant["operation"], grant["resource_id"])
        except Exception as exc:                       # noqa: BLE001 — the screen says why
            self._detail.setPlainText(f"Not revoked: {exc}")
            return {"ok": False, "error": str(exc)}
        self.refresh()
        if not revoked:
            self._detail.setPlainText("That grant was already gone.")
            return {"ok": False, "error": "already gone"}
        self._detail.setPlainText(
            f"Revoked: {grant['operation']} on {grant['resource_id']} for {grant['profile']}. "
            f"It has to ask again.")
        return {"ok": True, "grant": grant}

    def grants(self) -> list[dict]:
        return list(self._grants)

    def detail(self) -> str:
        return self._detail.toPlainText()
