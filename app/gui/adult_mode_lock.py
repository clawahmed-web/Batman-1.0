"""Lock cover and lock guard for Adult Fantasy Mode.

The guard watches the main window and locks the mode when the app goes to the
background, is minimised, or is closed. The cover hides everything the window
shows until the mode password is entered.

Deliberately absent: any path through ``core.inputlock``. That module can be
opened with a licence key, and a licence key must never unlock this mode. The
cover accepts the mode password only, and it calls ``core.adult_mode`` directly.
"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer
from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from core import adult_mode
from core import adult_mode_autolock as autolock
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
    """Lock the mode when the window leaves the foreground, closes, or goes quiet.

    The window events are watched here; the decision about being idle comes from
    ``core.adult_mode_autolock``, so the rule that says how long a person may be away is in
    one place and can be tested without a window.
    """

    def __init__(self, window: QWidget, cover: AdultModeCover | None = None,
                 policy: autolock.AutoLock | None = None, tick_ms: int = 30000):
        super().__init__(window)
        self._window = window
        self._cover = cover
        self._policy = policy
        self._timer = None
        self._tick_ms = tick_ms

    def attach(self) -> None:
        self._window.installEventFilter(self)
        if self._policy is not None:
            self._timer = QTimer(self)
            self._timer.setInterval(max(1000, int(self._tick_ms)))
            self._timer.timeout.connect(self.check_idle)
            self._timer.start()

    def detach(self) -> None:
        self._window.removeEventFilter(self)
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def check_idle(self) -> bool:
        """Ask the policy whether the mode has been left alone long enough to lock."""
        if self._policy is None:
            return False
        decision = self._policy.tick()
        if decision["lock"]:
            self.lock_now()
            return True
        return False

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
        if self._policy is not None and event.type() in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.KeyPress,
            QEvent.Type.Wheel,
        ):
            self._policy.seen()
        return False
