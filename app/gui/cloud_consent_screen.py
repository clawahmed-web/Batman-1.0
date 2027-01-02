"""The cloud screen: which hosted model this build can reach, what it would be sent, and the yes.

The rule this screen exists for: nothing leaves this machine for a hosted model until the person
says so, the answer belongs to one model, and refusing is the same size as agreeing. The screen
names exactly what would leave - "the words you type", not "data" - keeps the answer with its date,
and offers to take it back.

It also refuses to promise: with no key on this machine, or no connection, it says so and the
buttons do nothing, because a choice that cannot be honoured is not a choice.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from core import model_consent as consent
from core.i18n import t


def _when(moment) -> str:
    import datetime
    return datetime.datetime.fromtimestamp(float(moment)).strftime("%Y-%m-%d")


class CloudConsentScreen(QDialog):
    """One row per hosted model: what it takes, what was answered, and the buttons."""

    def __init__(self, profile_id: str = "alfred", parent=None, online: bool = True,
                 has_key: bool | None = None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("cloud.title"))
        self.setMinimumWidth(640)
        self._profile = profile_id
        self._online = bool(online)
        self._has_key = consent.has_key() if has_key is None else bool(has_key)
        self._layout = QVBoxLayout(self)
        self._rows = []
        self._status = None
        self._build()

    # -- what the window shows ---------------------------------------------
    def _build(self) -> None:
        """Draw the screen once. Building it again replaces what is there, never stacks it."""
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._rows = []
        self._status = QLabel("")
        self._status.setWordWrap(True)
        intro = QLabel(t("cloud.intro"))
        intro.setWordWrap(True)
        self._layout.addWidget(intro)
        can_ask, why = consent.can_ask(consent.GEMINI, online=self._online, has_key=self._has_key)
        for row in consent.configured(self._profile):
            self._row_widget(row, enabled=can_ask)
        if not can_ask:
            self._status.setText(why)
        self._layout.addWidget(self._status)

    def _row_widget(self, row: dict, enabled: bool) -> None:
        title = QLabel(f"{row['model']} ({row['provider']})")
        self._layout.addWidget(title)
        leaves = QLabel(t("cloud.sends") + ": " + ", ".join(row["sends"]))
        leaves.setWordWrap(True)
        self._layout.addWidget(leaves)
        state = QLabel(self._state_text(row))
        state.setWordWrap(True)
        self._layout.addWidget(state)
        allow = QPushButton(t("cloud.allow"))
        refuse = QPushButton(t("cloud.refuse"))
        withdraw = QPushButton(t("cloud.withdraw"))
        for button in (allow, refuse, withdraw):
            button.setEnabled(enabled)
            if not enabled:
                # A choice that cannot be honoured must not look like a choice.
                button.setStyleSheet("color: #7a7a7a;")
        allow.clicked.connect(lambda _=False, m=row["model"]: self.allow(m))
        refuse.clicked.connect(lambda _=False, m=row["model"]: self.refuse(m))
        withdraw.clicked.connect(lambda _=False, m=row["model"]: self.withdraw(m))
        for button in (allow, refuse, withdraw):
            self._layout.addWidget(button)
        self._rows.append({"model": row["model"], "state": state,
                           "allow": allow, "refuse": refuse, "withdraw": withdraw})

    def _state_text(self, row: dict) -> str:
        if row["state"] == "allowed":
            return t("cloud.state_allowed", date=_when(row["at"]))
        if row["state"] == "refused":
            return t("cloud.state_refused", date=_when(row["at"]))
        return t("cloud.state_not_asked")

    # -- what a person can do ----------------------------------------------
    def allow(self, model_id: str) -> bool:
        return self._answer(model_id, True)

    def refuse(self, model_id: str) -> bool:
        return self._answer(model_id, False)

    def _answer(self, model_id: str, accepted: bool) -> bool:
        can_ask, why = consent.can_ask(consent.GEMINI, online=self._online, has_key=self._has_key)
        if not can_ask:
            self._status.setText(why)
            return False
        model = consent.GEMINI
        if model.model_id != model_id:
            raise ValueError(f"no such cloud model here: {model_id}")
        consent.record_cloud_consent(model, profile_id=self._profile, accepted=accepted)
        self._refresh()
        self._status.setText(t("cloud.saved"))
        return True

    def withdraw(self, model_id: str) -> bool:
        model = consent.GEMINI
        if model.model_id != model_id:
            raise ValueError(f"no such cloud model here: {model_id}")
        took = consent.withdraw_cloud_consent(model, profile_id=self._profile)
        self._refresh()
        self._status.setText(t("cloud.withdrawn") if took else t("cloud.nothing_to_withdraw"))
        return took

    def _refresh(self) -> None:
        rows = {row["model"]: row for row in consent.configured(self._profile)}
        for row in self._rows:
            row["state"].setText(self._state_text(rows[row["model"]]))

    # -- what a test can ask -----------------------------------------------
    def rows(self) -> list:
        return consent.configured(self._profile)

    def status_text(self) -> str:
        return self._status.text()

    def buttons_enabled(self) -> bool:
        return all(row["allow"].isEnabled() for row in self._rows)
