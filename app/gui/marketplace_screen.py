"""The marketplace screen: what the catalogue offers, what is here, and what is refused.

The rules this screen exists for: it shows the state of every entry as one word, it
names the catalogue's own problems instead of hiding them behind an empty list, and the
install button works only for an entry that is a folder this build can read. A link
entry says it is a link and the button does nothing, because a download that cannot
happen is not an install.

Nothing here decides anything: the reading, the states and the install all come from
`core.marketplace`, so the screen and the tests look at the same answer.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QVBoxLayout)

from core import i18n
from core import marketplace as market
from core.i18n import t
from gui.bidi import isolate

STATE_WORDS = {
    "installed": "INSTALLED",
    "available": "AVAILABLE",
    "link": "LINK - NOT INSTALLED HERE",
    "problem": "CANNOT BE USED",
}

#: The same four words in the sentence table. A state is named, never shown as its own key.
STATE_KEYS = {
    "installed": "market.state.installed",
    "available": "market.state.available",
    "link": "market.state.link",
    "problem": "market.state.problem",
}


def state_word(state: str) -> str:
    """What one state is called in the interface language."""
    key = STATE_KEYS.get(state)
    return t(key) if key else isolate(state)


def default_paths() -> dict:
    """Where the catalogue and the plugins folder live for this build."""
    plugins = Path(__file__).resolve().parents[1] / "plugins"
    return {"catalogue": plugins / market.CATALOGUE_NAME, "plugins": plugins}


class MarketplaceScreen(QDialog):
    """One row per automation: what it does, what it asks for, and where it stands."""

    def __init__(self, parent=None, catalogue=None, plugins_dir=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("market.title"))
        self._rtl = i18n.current() == "ar"
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._rtl
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(720)
        places = default_paths()
        self.catalogue_path = Path(catalogue) if catalogue else places["catalogue"]
        self.plugins_dir = Path(plugins_dir) if plugins_dir else places["plugins"]
        self._layout = QVBoxLayout(self)
        self.search = QLineEdit(self)
        self.search.setPlaceholderText(t("market.search"))
        self.search.setAccessibleName(t("market.search_name"))
        self.search.textChanged.connect(self.refresh)
        self._layout.addWidget(self.search)
        self.rows_box = QVBoxLayout()
        self._layout.addLayout(self.rows_box)
        self.problems_label = QLabel("", self)
        self.problems_label.setWordWrap(True)
        self.problems_label.setAccessibleName(t("market.problems_name"))
        self.problems_label.setAccessibleName(t("market.problems_name"))
        self._layout.addWidget(self.problems_label)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        self.status.setAccessibleName(t("market.status_name"))
        self._layout.addWidget(self.status)
        self.rows = []
        self.refresh()

    # -- what the window shows ---------------------------------------------
    def page(self) -> dict:
        """The answer the screen is drawn from, read fresh every time."""
        return market.screen(market.load(self.catalogue_path), self.plugins_dir,
                             self.search.text())

    def refresh(self) -> None:
        while self.rows_box.count():
            item = self.rows_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        page = self.page()
        self.rows = []
        for row in page["rows"]:
            self.rows.append(self._row(row))
        problems = page["problems"]
        self.problems_label.setText(
            t("market.problems", problems=" | ".join(isolate(item) for item in problems))
            if problems else t("market.no_problems"))
        return None

    def _row(self, row: dict) -> dict:
        holder = QLabel(self)
        #: One isolated run, so the comma between two names stays between them in a right-to-left
        #: line instead of jumping in front of the second name.
        asked = isolate(", ".join(row["capabilities"])) or t("market.nothing_asked")
        holder.setText(t("market.row", name=isolate(row["name"]),
                         version=isolate(row["version"]),
                         state=state_word(row["state"]),
                         description=isolate(row["description"]), asked=asked))
        holder.setWordWrap(True)
        self.rows_box.addWidget(holder)
        button = None
        if row["state"] == "available":
            button = QPushButton(t("market.install"), self)
            button.setObjectName("install_" + row["name"])
            button.clicked.connect(lambda _=False, name=row["name"]: self.install(name))
            self.rows_box.addWidget(button)
        return {"label": holder, "button": button, "name": row["name"], "state": row["state"]}

    # -- the one action -----------------------------------------------------
    def install(self, name: str) -> dict:
        """Install one entry by name, and say what happened in the window's own words."""
        page = self.page()
        entry = next((item for item in market.load(self.catalogue_path)["entries"]
                      if item["name"] == name), None)
        if entry is None:
            self.status.setText(t("market.no_such_entry", name=isolate(name)))
            return {"installed": False, "reason": "no such entry"}
        try:
            answer = market.install(entry, self.plugins_dir)
        except Exception as exc:  # the marketplace and the plugin loader both refuse by raising
            self.status.setText(t("market.not_installed", name=isolate(name),
                                  reason=isolate(str(exc))))
            return {"installed": False, "reason": str(exc)}
        self.status.setText(t("market.installed_at", name=isolate(name),
                              path=isolate(str(answer["path"]))))
        self.refresh()
        return {"installed": True, "answer": answer, "page": page}
