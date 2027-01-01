"""What works without a connection, said before the connection is gone.

`core.offline_capabilities` names every feature and what it needs, and no screen showed it. SETUP >
OFFLINE is that screen: it tries one real connection, then splits the features into what works,
what works with less, and what is blocked - and says which of those three answers the check gave,
because a check that could not run is not the same as being offline.

Nothing here is guessed: the list is the module's own data, and the connection state comes from an
attempt that either opened or did not.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from core import connectivity, offline_capabilities
from core.i18n import t


class OfflineScreen(QDialog):
    """What works now, what works with less, and what needs the internet."""

    def __init__(self, probe=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("offline.title"))
        self.setMinimumWidth(560)
        self._probe = probe or connectivity.check
        layout = QVBoxLayout(self)

        self._state = QLabel("")
        self._state.setWordWrap(True)
        self._state.setAccessibleName("Connection state")
        layout.addWidget(self._state)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName("What works without a connection")
        self._body.setAccessibleDescription(
            "Every feature the app offers, split into what works, what works with less, and what "
            "needs the internet.")
        self._body.setMinimumHeight(260)
        layout.addWidget(self._body)

        refresh = QPushButton(t("offline.check"))
        refresh.setAccessibleName("Check the connection again")
        refresh.clicked.connect(self.refresh)
        layout.addWidget(refresh)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def refresh(self) -> dict:
        try:
            checked = self._probe()
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            checked = {"state": connectivity.UNKNOWN, "online": False, "detail": str(exc),
                       "tried": ""}
        state = checked.get("state", connectivity.UNKNOWN)
        self._state.setText(t(f"offline.{state}") + (
            f" — {checked.get('tried')}" if checked.get("tried") else "") + (
            f" ({checked.get('detail')})" if checked.get("detail") else ""))
        body = offline_capabilities.report(bool(checked.get("online")))
        lines = [offline_capabilities.summary(bool(checked.get("online"))), ""]
        for title, group in ((t("offline.works"), body["works"]),
                             (t("offline.degraded"), body["degraded"]),
                             (t("offline.blocked"), body["blocked"])):
            if not group:
                continue
            lines.append(f"{title} ({len(group)})")
            lines.extend(f"  {feature}" for feature in group)
            lines.append("")
        self._body.setPlainText("\n".join(lines).strip())
        return {"state": state, "blocked": len(body["blocked"])}
