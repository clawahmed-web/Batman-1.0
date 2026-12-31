"""What the model in use costs and where the words go, said before the question is asked.

`core.cost_privacy` could answer that and nothing in the interface ever asked it. Ahmed's rule of
31 Dec makes that a fault, so this screen is the reachable end: SETUP > COST & PRIVACY reads the model
the app is actually pointed at, and says the three things a person can act on - is this on the machine
or leaving it, to whom, and is there a price at all.

Two deliberate silences:
* No price is invented. The app has no price table, so the answer is "no price is recorded for this
  one" rather than a number somebody would budget on.
* No retention period is invented. When the provider's policy is not in the app, the screen says the
  retention is not stated.
"""
from __future__ import annotations

import urllib.parse

from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from core import cost_privacy
from core.i18n import t

_LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")


def is_local(base_url: str) -> bool:
    """Whether the configured endpoint is this machine, which is the difference that matters."""
    host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").lower()
    return host in _LOCAL_HOSTS or host.endswith(".localhost")


def advice_for(base_url: str, model: str) -> cost_privacy.Advice:
    """The advice for the model the app is pointed at, from facts and not from guesses."""
    host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").lower() or "unknown"
    local = is_local(base_url)
    task = cost_privacy.Task(
        provider=host,
        model=str(model or "unknown"),
        input_tokens=0,
        output_tokens=0,
        retention=cost_privacy.NONE if local else cost_privacy.UNKNOWN,
        local=local,
    )
    return cost_privacy.advise(task, cost_privacy.Catalog())


class CostScreen(QDialog):
    """Where the data goes and whether a price is known, for the model in use."""

    def __init__(self, *, base_url: str = "", model: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("cost.title"))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)

        self._where = QLabel("")
        self._where.setWordWrap(True)
        layout.addWidget(self._where)

        self._notes = QPlainTextEdit()
        self._notes.setReadOnly(True)
        self._notes.setFixedHeight(150)
        layout.addWidget(self._notes)

        self._prices = QLabel(t("cost.no_prices"))
        self._prices.setWordWrap(True)
        layout.addWidget(self._prices)

        row = QHBoxLayout()
        self._refresh = QPushButton(t("cost.refresh"))
        self._refresh.clicked.connect(self.reload)
        self._close = QPushButton(t("cost.close"))
        self._close.clicked.connect(self.accept)
        row.addWidget(self._refresh)
        row.addWidget(self._close)
        layout.addLayout(row)

        self._base_url = base_url
        self._model = model
        self.reload()

    def reload(self) -> cost_privacy.Advice:
        advice = advice_for(self._base_url, self._model)
        self._where.setText(f"{t('cost.model', model=str(self._model or '—'))}  ·  {advice.text()}")
        self._notes.setPlainText("\n".join(f"• {note}" for note in advice.notes))
        return advice

    def where_text(self) -> str:
        return self._where.text()

    def notes_text(self) -> str:
        return self._notes.toPlainText()
