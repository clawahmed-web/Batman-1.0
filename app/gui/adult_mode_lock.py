"""Lock cover and lock guard for Adult Fantasy Mode.

The guard watches the main window and locks the mode when the app goes to the
background, is minimised, or is closed. The cover hides everything the window
shows until the mode password is entered.

Deliberately absent: any path through ``core.inputlock``. That module can be
opened with a licence key, and a licence key must never unlock this mode. The
cover accepts the mode password only, and it calls ``core.adult_mode`` directly.
"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from core import adult_mode
from core.i18n import t


class AdultModeCover(QWidget):
    """Full-window cover that hides all content while the mode is locked."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("adultModeCover")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        layout = QVBoxLayout(self)
        layout.addStretch(1)
        title = QLabel(t("adult_mode.cover_title"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setAccessibleName("Adult Fantasy Mode locked")
        layout.addWidget(title)

        self._password = QLineEdit()
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.setPlaceholderText(t("adult_mode.cover_password"))
        self._password.setAccessibleName("Adult Fantasy Mode password")
        self._password.returnPressed.connect(self.try_unlock)
        layout.addWidget(self._password)

        self._message = QLabel("")
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message.setWordWrap(True)
        layout.addWidget(self._message)

        self._button = QPushButton(t("adult_mode.unlock"))
        self._button.setAccessibleName("Unlock Adult Fantasy Mode")
        self._button.clicked.connect(self.try_unlock)
        layout.addWidget(self._button)
        layout.addStretch(1)
        self.hide()

    def try_unlock(self) -> bool:
        typed = self._password.text()
        self._password.clear()
        if not typed:
            return False
        try:
            adult_mode.unlock(typed)
        except adult_mode.AdultModeError as exc:
            self._message.setText(str(exc))
            return False
        self._message.setText("")
        self.hide()
        return True

    def reveal(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.show()
        self.raise_()
        self._password.setFocus()

    def keyPressEvent(self, event):  # noqa: N802 - Qt override
        # Nothing behind the cover may receive keys, including shortcuts.
        event.accept()


class AdultModeLockGuard(QObject):
    """Lock the mode when the window leaves the foreground or closes."""

    def __init__(self, window: QWidget, cover: AdultModeCover | None = None):
        super().__init__(window)
        self._window = window
        self._cover = cover

    def attach(self) -> None:
        self._window.installEventFilter(self)

    def detach(self) -> None:
        self._window.removeEventFilter(self)

    def lock_now(self) -> None:
        try:
            status = adult_mode.status()
        except adult_mode.AdultModeError:
            return
        if not status["activated"] or status["state"] == adult_mode.STATE_OFF:
            return
        adult_mode.lock()
        if self._cover is not None:
            self._cover.reveal()

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        if obj is not self._window:
            return False
        if event.type() in (
            QEvent.Type.WindowStateChange,
            QEvent.Type.Hide,
            QEvent.Type.Close,
        ):
            self.lock_now()
        return False
