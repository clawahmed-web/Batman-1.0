"""What works without a connection, said before the connection is gone.

`core.offline_capabilities` names every feature and what it needs, and no screen showed it. SETUP >
OFFLINE is that screen: it tries one real connection, then splits the features into what works,
what works with less, and what is blocked - and says which of those three answers the check gave,
because a check that could not run is not the same as being offline.

Nothing here is guessed: the list is the module's own data, and the connection state comes from an
attempt that either opened or did not.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextOption
from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from core import connectivity, i18n, offline_capabilities
from core.i18n import lookup, t
from gui.bidi import isolate


#: The three connection states, by key. A key built from a value is a key the word gate cannot
#: check.
_STATE_KEYS = {
    connectivity.ONLINE: "offline.online",
    connectivity.OFFLINE: "offline.offline",
    connectivity.UNKNOWN: "offline.unknown",
}


def _feature(name: str) -> str:
    """The feature's own name in the user's language, and the identifier when the table has none."""
    return lookup(f"offline.feature.{name}") or isolate(name)


class OfflineScreen(QDialog):
    """What works now, what works with less, and what needs the internet."""

    #: The list is as tall as what is in it. No ceiling: eighteen features are longer than any box
    #: worth scrolling in, and a scrollbar inside a small box in a big window is worse than a tall
    #: window.
    MIN_BODY = 100

    def __init__(self, probe=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("offline.title"))
        self._rtl = i18n.current() == "ar"
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._rtl
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(560)
        self._probe = probe or connectivity.check
        layout = QVBoxLayout(self)

        self._state = QLabel("")
        self._state.setWordWrap(True)
        self._state.setAccessibleName(t("offline.state_accessible"))
        layout.addWidget(self._state)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName(t("offline.body_accessible"))
        self._body.setAccessibleDescription(t("offline.body_description"))
        self._body.setMinimumHeight(self.MIN_BODY)
        self._body.document().setDefaultTextOption(
            QTextOption(Qt.AlignmentFlag.AlignRight if self._rtl else Qt.AlignmentFlag.AlignLeft))
        layout.addWidget(self._body)

        refresh = QPushButton(t("offline.check"))
        refresh.setAccessibleName(t("offline.check_accessible"))
        refresh.clicked.connect(self.refresh)
        layout.addWidget(refresh)

        close_btn = QPushButton(t("offline.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def _fit_body(self) -> None:
        """Give the list the height of its own content, between the two limits."""
        width = (self._body.viewport().width() or self._body.width()
                 or max(200, self.width() - 40))
        usable = max(60, width - 8)
        metrics = self._body.fontMetrics()
        rows = 0
        for line in (self._body.toPlainText().splitlines() or [""]):
            rows += 1 + metrics.horizontalAdvance(line) // usable
        margin = int(self._body.document().documentMargin())
        # One row more than the text: the last line that wraps past the edge would sit under the
        # scrollbar without it.
        wanted = (rows + 1) * metrics.lineSpacing() + 2 * margin + 10
        height = max(self.MIN_BODY, wanted)
        if self._body.height() != height:
            self._body.setFixedHeight(height)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_body()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._fit_body()

    def refresh(self) -> dict:
        try:
            checked = self._probe()
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            checked = {"state": connectivity.UNKNOWN, "online": False, "detail": str(exc),
                       "tried": ""}
        state = checked.get("state", connectivity.UNKNOWN)
        self._state.setText(t(_STATE_KEYS.get(state, "offline.unknown")) + (
            f" — {isolate(checked.get('tried'))}" if checked.get("tried") else "") + (
            f" ({isolate(checked.get('detail'))})" if checked.get("detail") else ""))
        body = offline_capabilities.report(bool(checked.get("online")))
        lines = [t("offline.summary_online" if body["online"] else "offline.summary_offline",
                   works=len(body["works"]), total=body["total"],
                   degraded=len(body["degraded"]), blocked=len(body["blocked"])), ""]
        for title, group in ((t("offline.works"), body["works"]),
                             (t("offline.degraded"), body["degraded"]),
                             (t("offline.blocked"), body["blocked"])):
            if not group:
                continue
            lines.append(t("offline.section", title=title, count=len(group)))
            lines.extend("  " + _feature(feature) for feature in group)
            lines.append("")
        self._body.setPlainText("\n".join(lines).strip())
        self._fit_body()
        return {"state": state, "blocked": len(body["blocked"])}
