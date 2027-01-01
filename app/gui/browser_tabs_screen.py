"""The tabs the assistant opened, on one screen: what is open, switch to one, close one.

The assistant opens real tabs in a real browser rather than drawing results inside itself, and until
now nothing in the program could say what those tabs were. That left the questions a person actually
asks - which tabs are open, who closes them, and what happens when the browser goes away - with no
answer anywhere on screen.

So this screen answers them, and it answers them honestly:

* It shows what the browser says is open, in the browser's own order, and it never invents a tab.
* When no controlled browser is running it says so, and says that nothing was started on its own:
  opening a browser is a bigger act than reading a list, so it is not done behind a refresh.
* It closes tabs only when asked, one at a time or all at once, and it says how many it closed.
* A browser that has been closed answers nothing, so the screen goes back to saying no controlled
  browser is running - the pages themselves stay open in whatever browser the person is using.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QPlainTextEdit,
                             QPushButton, QVBoxLayout)


class BrowserTabsScreen(QDialog):
    """What the controlled browser has open, read from the browser itself."""

    def __init__(self, tabs_factory=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet, fit_wrapped_text
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("BROWSER TABS")
        self.setMinimumWidth(720)
        self._tabs_factory = tabs_factory or _default_tabs
        self._tabs: list = []

        layout = QVBoxLayout(self)

        head = QLabel(
            "The pages the assistant opens are real tabs in a real browser, not a screen inside "
            "the program. This is what that browser says is open right now. Nothing here starts a "
            "browser: if none is running, it says so and leaves it alone.")
        head.setAccessibleName("What this screen is")
        fit_wrapped_text(head, 680)
        layout.addWidget(head)

        # The list takes whatever height the window has; the answer under it is one or two lines
        # and does not reserve a box of its own. A window with two empty boxes in it reads as
        # broken even when every word in it is true.
        self._list = QListWidget()
        self._list.setAccessibleName("Open tabs")
        self._list.setMinimumHeight(140)
        layout.addWidget(self._list, 1)

        # When there is nothing to list, an empty list is a big frame around nothing: the answer
        # stands on its own, centred, and the list appears only when it has rows in it.
        self._empty = QLabel("")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setWordWrap(True)
        self._empty.setAccessibleName("Why there is nothing to show")
        layout.addWidget(self._empty, 1)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(52)
        self._detail.setAccessibleName("What the browser answered")
        layout.addWidget(self._detail)

        row = QHBoxLayout()
        self._switch_btn = QPushButton("SWITCH TO THIS TAB")
        self._switch_btn.setAccessibleName("Switch to the selected tab")
        self._switch_btn.clicked.connect(self.switch_to_selected)
        row.addWidget(self._switch_btn)

        self._close_btn = QPushButton("CLOSE THIS TAB")
        self._close_btn.setAccessibleName("Close the selected tab")
        self._close_btn.clicked.connect(self.close_selected)
        row.addWidget(self._close_btn)

        self._close_all_btn = QPushButton("CLOSE ALL")
        self._close_all_btn.setAccessibleName("Close every tab this screen can see")
        self._close_all_btn.clicked.connect(self.close_all)
        row.addWidget(self._close_all_btn)

        self._refresh_btn = QPushButton("REFRESH")
        self._refresh_btn.setAccessibleName("Ask the browser again what is open")
        self._refresh_btn.clicked.connect(self.refresh)
        row.addWidget(self._refresh_btn)
        layout.addLayout(row)

        close_btn = QPushButton("CLOSE")
        close_btn.setAccessibleName("Close this screen")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    # -- reading -----------------------------------------------------------
    def refresh(self) -> int:
        """Ask the browser what is open, and say plainly when nothing answers."""
        self._list.clear()
        self._tabs = []
        try:
            tabs = self._tabs_factory()
            self._tabs = list(tabs.list())
        except Exception as exc:                    # noqa: BLE001 — the screen says why
            self._empty.setText(
                "No controlled browser is running, so there is nothing to show.\n"
                f"({exc})\n"
                "Nothing was started: opening a browser is left to the person.")
            self._detail.setPlainText("")
            self._show_list(False)
            self._set_buttons(False)
            return 0
        for tab in self._tabs:
            self._list.addItem(_label(tab))
        if self._tabs:
            self._list.setCurrentRow(0)
            self._empty.setText("")
            self._detail.setPlainText(f"{len(self._tabs)} tab(s) open in the controlled browser.")
            self._show_list(True)
            self._set_buttons(True)
        else:
            self._empty.setText("The browser is running and has no page open.")
            self._detail.setPlainText("")
            self._show_list(False)
            self._set_buttons(False)
        return len(self._tabs)

    def _show_list(self, visible: bool) -> None:
        """The list and its answer belong together; an empty box is never shown for its own sake."""
        self._list.setVisible(visible)
        self._empty.setVisible(not visible)
        self._detail.setVisible(bool(self._detail.toPlainText().strip()))

    def _set_buttons(self, enabled: bool) -> None:
        """A button that cannot do anything is hidden, not left greyed out for decoration."""
        for button in (self._switch_btn, self._close_btn, self._close_all_btn):
            button.setEnabled(enabled)
            button.setVisible(enabled)

    # -- acting ------------------------------------------------------------
    def _selected(self):
        row = self._list.currentRow()
        if row < 0 or row >= len(self._tabs):
            return None
        return self._tabs[row]

    def switch_to_selected(self) -> dict:
        tab = self._selected()
        if tab is None:
            return {"ok": False, "why": "no tab is selected"}
        try:
            self._tabs_factory().switch(tab.id)
        except Exception as exc:                    # noqa: BLE001 — the screen says why
            self._detail.setPlainText(f"The tab was not brought to the front: {exc}")
            return {"ok": False, "why": str(exc)}
        self._detail.setPlainText(f"Brought to the front: {tab.title or tab.url}")
        return {"ok": True, "id": tab.id}

    def close_selected(self) -> dict:
        tab = self._selected()
        if tab is None:
            return {"ok": False, "why": "no tab is selected"}
        try:
            self._tabs_factory().close(tab.id)
        except Exception as exc:                    # noqa: BLE001 — the screen says why
            self._detail.setPlainText(f"The tab was not closed: {exc}")
            return {"ok": False, "why": str(exc)}
        self._detail.setPlainText(f"Closed: {tab.title or tab.url}")
        self.refresh()
        self._detail.setVisible(True)
        return {"ok": True, "id": tab.id}

    def close_all(self) -> int:
        if not self._tabs:
            return 0
        try:
            closed = self._tabs_factory().close_all()
        except Exception as exc:                    # noqa: BLE001 — the screen says why
            self._detail.setPlainText(f"The tabs were not closed: {exc}")
            return 0
        self.refresh()
        self._detail.setPlainText(f"Closed {closed} tab(s).")
        self._detail.setVisible(True)
        return closed

    # -- what a caller can ask ---------------------------------------------
    def tabs(self) -> list[str]:
        return [self._list.item(index).text() for index in range(self._list.count())]

    def detail(self) -> str:
        """Whatever the screen is saying right now, from the box or from the empty state."""
        return self._detail.toPlainText() or self._empty.text()


def _label(tab) -> str:
    """One tab as a line a person can read, without saying the same thing twice."""
    title = str(getattr(tab, "title", "") or "").strip()
    url = str(getattr(tab, "url", "") or "").strip()
    if title and title != url:
        return f"{title} · {url}" if url else title
    return url or "a tab with no address yet"


def _default_tabs():
    """The controlled browser on its usual port, without starting one."""
    from core.browser_tabs import HttpTransport, Tabs

    return Tabs(HttpTransport())
