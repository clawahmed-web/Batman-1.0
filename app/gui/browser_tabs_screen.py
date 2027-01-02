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

from core import i18n
from core.i18n import count_form, t
from gui.bidi import isolate

#: A counting line has one sentence per count form, so the number picks the sentence instead of
#: being dropped into one. A key built by joining strings is a key the word gate cannot check,
#: so the four keys are named here in full.
COUNT_KEYS = {
    "one": "browser.count.one",
    "two": "browser.count.two",
    "few": "browser.count.few",
    "many": "browser.count.many",
}
CLOSED_KEYS = {
    "one": "browser.closed_count.one",
    "two": "browser.closed_count.two",
    "few": "browser.closed_count.few",
    "many": "browser.closed_count.many",
}


def counted(keys: dict, number: int) -> str:
    """One counting sentence, in the form the number takes."""
    return t(keys[count_form(number)], count=number)

from core import i18n
from core.i18n import count_form, t
from gui.bidi import align_text_box, isolate

#: A counting line has one sentence per count form, so the number picks the sentence instead of
#: being dropped into one. A key built by joining strings is a key the word gate cannot check,
#: so the four keys are named here in full.
COUNT_KEYS = {
    "one": "browser.count.one",
    "two": "browser.count.two",
    "few": "browser.count.few",
    "many": "browser.count.many",
}
CLOSED_KEYS = {
    "one": "browser.closed_count.one",
    "two": "browser.closed_count.two",
    "few": "browser.closed_count.few",
    "many": "browser.closed_count.many",
}


def counted(keys: dict, number: int) -> str:
    """One counting sentence, in the form the number takes."""
    return t(keys[count_form(number)], count=number)


class BrowserTabsScreen(QDialog):
    """What the controlled browser has open, read from the browser itself."""

    def __init__(self, tabs_factory=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet, fit_wrapped_text
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("browser.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(720)
        self._tabs_factory = tabs_factory or _default_tabs
        self._tabs: list = []

        layout = QVBoxLayout(self)

        head = QLabel(t("browser.head"))
        head.setAccessibleName(t("browser.head_name"))
        fit_wrapped_text(head, 680)
        layout.addWidget(head)

        # The list takes whatever height the window has; the answer under it is one or two lines
        # and does not reserve a box of its own. A window with two empty boxes in it reads as
        # broken even when every word in it is true.
        self._list = QListWidget()
        self._list.setAccessibleName(t("browser.list_name"))
        self._list.setMinimumHeight(140)
        layout.addWidget(self._list, 1)

        # When there is nothing to list, an empty list is a big frame around nothing: the answer
        # stands on its own, centred, and the list appears only when it has rows in it.
        self._empty = QLabel("")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setWordWrap(True)
        self._empty.setAccessibleName(t("browser.empty_name"))
        layout.addWidget(self._empty, 1)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(52)
        self._detail.setAccessibleName(t("browser.detail_name"))
        align_text_box(self._detail)
        layout.addWidget(self._detail)

        row = QHBoxLayout()
        self._switch_btn = QPushButton(t("browser.switch"))
        self._switch_btn.setAccessibleName(t("browser.switch_name"))
        self._switch_btn.clicked.connect(self.switch_to_selected)
        row.addWidget(self._switch_btn)

        self._close_btn = QPushButton(t("browser.close_tab"))
        self._close_btn.setAccessibleName(t("browser.close_tab_name"))
        self._close_btn.clicked.connect(self.close_selected)
        row.addWidget(self._close_btn)

        self._close_all_btn = QPushButton(t("browser.close_all"))
        self._close_all_btn.setAccessibleName(t("browser.close_all_name"))
        self._close_all_btn.clicked.connect(self.close_all)
        row.addWidget(self._close_all_btn)

        self._refresh_btn = QPushButton(t("browser.refresh"))
        self._refresh_btn.setAccessibleName(t("browser.refresh_name"))
        self._refresh_btn.clicked.connect(self.refresh)
        row.addWidget(self._refresh_btn)
        layout.addLayout(row)

        close_btn = QPushButton(t("browser.close"))
        close_btn.setAccessibleName(t("browser.close_name"))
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
                t("browser.no_browser") + "\n"
                f"({isolate(str(exc))})\n" + t("browser.no_browser_started"))
            self._detail.setPlainText("")
            self._show_list(False)
            self._set_buttons(False)
            return 0
        for tab in self._tabs:
            self._list.addItem(_label(tab))
        if self._tabs:
            self._list.setCurrentRow(0)
            self._empty.setText("")
            self._detail.setPlainText(counted(COUNT_KEYS, len(self._tabs)))
            self._show_list(True)
            self._set_buttons(True)
        else:
            self._empty.setText(t("browser.no_page"))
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
            self._detail.setPlainText(t("browser.front_failed", why=isolate(str(exc))))
            return {"ok": False, "why": str(exc)}
        self._detail.setPlainText(t("browser.front_ok", tab=isolate(tab.title or tab.url)))
        return {"ok": True, "id": tab.id}

    def close_selected(self) -> dict:
        tab = self._selected()
        if tab is None:
            return {"ok": False, "why": "no tab is selected"}
        try:
            self._tabs_factory().close(tab.id)
        except Exception as exc:                    # noqa: BLE001 — the screen says why
            self._detail.setPlainText(t("browser.close_failed", why=isolate(str(exc))))
            return {"ok": False, "why": str(exc)}
        self._detail.setPlainText(t("browser.closed_one", tab=isolate(tab.title or tab.url)))
        self.refresh()
        self._detail.setVisible(True)
        return {"ok": True, "id": tab.id}

    def close_all(self) -> int:
        if not self._tabs:
            return 0
        try:
            closed = self._tabs_factory().close_all()
        except Exception as exc:                    # noqa: BLE001 — the screen says why
            self._detail.setPlainText(t("browser.close_all_failed", why=isolate(str(exc))))
            return 0
        self.refresh()
        self._detail.setPlainText(counted(CLOSED_KEYS, closed))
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
        return f"{isolate(title)} · {isolate(url)}" if url else isolate(title)
    return isolate(url) or t("browser.no_address")


def _default_tabs():
    """The controlled browser on its usual port, without starting one."""
    from core.browser_tabs import HttpTransport, Tabs

    return Tabs(HttpTransport())
