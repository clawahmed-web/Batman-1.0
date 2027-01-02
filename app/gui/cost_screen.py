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

from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from PyQt6.QtCore import Qt

from core import cost_privacy, i18n
from core.i18n import t

# The reading of the endpoint and the advice itself live in core.cost_privacy, so they can be tested
# on a machine with no Qt. This file draws them.
is_local = cost_privacy.is_local
advice_for = cost_privacy.advice_for

from gui.bidi import align_text_box


class CostScreen(QDialog):
    """Where the data goes and whether a price is known, for the model in use."""

    def __init__(self, *, base_url: str = "", model: str = "", parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("cost.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)

        self._where = QLabel("")
        self._where.setWordWrap(True)
        layout.addWidget(self._where)

        self._notes = QPlainTextEdit()
        align_text_box(self._notes)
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
