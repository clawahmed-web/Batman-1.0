"""Qt entry screen for Adult Fantasy Mode.

Two screens only: activation (18+ attestation, password, and the one-time
recovery key) and unlock. This module renders no story content and knows nothing
about the engine; it calls ``core.adult_mode`` and reports the outcome.

The recovery key is shown exactly once, on the activation screen, and the dialog
refuses to close until the user confirms they have stored it.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QVBoxLayout,
)

from core import adult_mode
from core.i18n import t


class AdultModeDialog(QDialog):
    """Activate or unlock Adult Fantasy Mode."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.title"))
        self.setMinimumWidth(520)
        self._recovery_key = ""
        self._key_acknowledged = False

        self._layout = QVBoxLayout(self)
        self._intro = QLabel()
        self._intro.setWordWrap(True)
        self._layout.addWidget(self._intro)

        self._age_box = QCheckBox(t("adult_mode.age_confirm"))
        self._age_box.setAccessibleName("Adult age confirmation")
        self._layout.addWidget(self._age_box)

        self._password = QLineEdit()
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.setPlaceholderText(t("adult_mode.password"))
        self._password.setAccessibleName("Adult Fantasy Mode password")
        self._layout.addWidget(self._password)

        self._confirm = QLineEdit()
        self._confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self._confirm.setPlaceholderText(t("adult_mode.password_repeat"))
        self._confirm.setAccessibleName("Repeat the Adult Fantasy Mode password")
        self._layout.addWidget(self._confirm)

        self._message = QLabel()
        self._message.setWordWrap(True)
        self._layout.addWidget(self._message)

        self._key_label = QLabel()
        self._key_label.setWordWrap(True)
        self._key_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._key_label.setAccessibleName("One-time recovery key")
        self._key_label.hide()
        self._layout.addWidget(self._key_label)

        self._key_saved = QCheckBox(t("adult_mode.key_stored"))
        self._key_saved.setAccessibleName("Recovery key stored")
        self._key_saved.hide()
        self._layout.addWidget(self._key_saved)

        buttons = QHBoxLayout()
        self._primary = QPushButton()
        self._primary.setAccessibleName("Confirm")
        self._primary.clicked.connect(self._submit)
        self._cancel = QPushButton(t("adult_mode.cancel"))
        self._cancel.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(self._cancel)
        buttons.addWidget(self._primary)
        self._layout.addLayout(buttons)

        self._refresh()

    # ── state ────────────────────────────────────────────────────────────────
    def _refresh(self) -> None:
        status = adult_mode.status()
        activating = not status["activated"]
        if activating:
            self._intro.setText(t("adult_mode.intro_activate"))
            self._primary.setText(t("adult_mode.activate"))
            self._confirm.show()
            self._age_box.show()
        else:
            self._intro.setText(t("adult_mode.intro_unlock"))
            self._primary.setText(t("adult_mode.unlock"))
            self._confirm.hide()
            self._age_box.hide()
        self._primary.setEnabled(not self._recovery_key)

    def _submit(self) -> None:
        if self._recovery_key:
            if not self._key_saved.isChecked():
                self._message.setText(t("adult_mode.key_needs_storing"))
                return
            self._key_acknowledged = True
            self.accept()
            return

        status = adult_mode.status()
        password = self._password.text()
        try:
            if not status["activated"]:
                if self._password.text() != self._confirm.text():
                    self._message.setText(t("adult_mode.passwords_differ"))
                    return
                self._recovery_key = adult_mode.activate(
                    password, confirm_adult=self._age_box.isChecked()
                )
                self._show_recovery_key(self._recovery_key)
                return
            adult_mode.unlock(password)
        except adult_mode.AdultModeError as exc:
            self._password.clear()
            self._message.setText(str(exc))
            return
        self.accept()

    def _show_recovery_key(self, key: str) -> None:
        self._password.clear()
        self._confirm.clear()
        self._password.hide()
        self._confirm.hide()
        self._age_box.hide()
        self._primary.setText(t("adult_mode.key_continue"))
        self._key_label.setText(t("adult_mode.recovery_key", key=key))
        self._key_label.show()
        self._key_saved.show()
        self._message.setText("")
        self._refresh_buttons_for_key()

    def _refresh_buttons_for_key(self) -> None:
        self._primary.setEnabled(True)
        self._cancel.setEnabled(False)

    # ── results ──────────────────────────────────────────────────────────────
    def recovery_key(self) -> str:
        return self._recovery_key

    def key_acknowledged(self) -> bool:
        return self._key_acknowledged

    def reject(self) -> None:  # noqa: D401 - Qt override
        if self._recovery_key and not self._key_acknowledged:
            QMessageBox.warning(
                self,
                t("adult_mode.key_not_stored_title"),
                t("adult_mode.key_not_stored_body"),
            )
            return
        super().reject()


def unlock_for_use(parent=None) -> bool:
    """Ask for the password and return True only when the mode is unlocked."""
    dialog = AdultModeDialog(parent)
    dialog.exec()
    return adult_mode.is_unlocked()
