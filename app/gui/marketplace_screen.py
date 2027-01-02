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

from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QVBoxLayout)

from core import marketplace as market
from core.i18n import t

STATE_WORDS = {
    "installed": "INSTALLED",
    "available": "AVAILABLE",
    "link": "LINK - NOT INSTALLED HERE",
    "problem": "CANNOT BE USED",
}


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
        self.setMinimumWidth(720)
        places = default_paths()
        self.catalogue_path = Path(catalogue) if catalogue else places["catalogue"]
        self.plugins_dir = Path(plugins_dir) if plugins_dir else places["plugins"]
        self._layout = QVBoxLayout(self)
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("Search automations")
        self.search.textChanged.connect(self.refresh)
        self._layout.addWidget(self.search)
        self.rows_box = QVBoxLayout()
        self._layout.addLayout(self.rows_box)
        self.problems_label = QLabel("", self)
        self.problems_label.setWordWrap(True)
        self._layout.addWidget(self.problems_label)
        self.status = QLabel("", self)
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
            "Catalogue problems: " + " | ".join(problems) if problems else "No problems in the catalogue.")
        return None

    def _row(self, row: dict) -> dict:
        holder = QLabel(self)
        asked = ", ".join(row["capabilities"]) or "nothing"
        holder.setText(f"{row['name']} {row['version']}  [{STATE_WORDS.get(row['state'], row['state'])}]\n"
                       f"{row['description']}\nAsks for: {asked}")
        holder.setWordWrap(True)
        self.rows_box.addWidget(holder)
        button = None
        if row["state"] == "available":
            button = QPushButton("INSTALL", self)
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
            self.status.setText(f"There is no entry called {name}.")
            return {"installed": False, "reason": "no such entry"}
        try:
            answer = market.install(entry, self.plugins_dir)
        except Exception as exc:  # the marketplace and the plugin loader both refuse by raising
            self.status.setText(f"{name} was not installed: {exc}")
            return {"installed": False, "reason": str(exc)}
        self.status.setText(f"{name} is installed at {answer['path']}.")
        self.refresh()
        return {"installed": True, "answer": answer, "page": page}
