"""The private space screen: where you are, what is open, and where the data goes.

Every part of the mode so far is a module with its own tests and no place on screen that shows
them together. This is that place, and it is deliberately a screen of indicators rather than of
controls: the mode state, the lock state, the character and the world in use, the sessions that
belong to this space, the memories with their scopes, and whether what is happening stays on the
machine or leaves it.

The screen holds no rules of its own. What it shows comes from the caller - the mode's own state,
the character and world lists, the sessions, the memories - so the rules stay in the modules that
were tested, and the screen cannot disagree with them. While the mode is locked it shows the lock
and nothing else, because a locked screen that still lists session names is a leak with a lock on
the door.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QListWidget, QPushButton, QVBoxLayout,
)

from core import adult_mode
from core.i18n import t


class AdultModeSpace(QDialog):
    """One screen that says where the person is in the mode and what is there."""

    def __init__(self, *, characters=(), worlds=(), sessions=(), memories=(), local=True,
                 on_lock=None, on_leave=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.space_title"))
        self.setMinimumWidth(560)
        self._layout = QVBoxLayout(self)
        self._lock_label = None
        self._lists = {}
        self._buttons = []
        self._on_lock = on_lock
        self._on_leave = on_leave

        if not adult_mode.is_unlocked():
            self._lock_label = QLabel(t("adult_mode.space_locked"))
            self._lock_label.setWordWrap(True)
            self._layout.addWidget(self._lock_label)
            return

        self._state = QLabel(t("adult_mode.space_open"))
        self._layout.addWidget(self._state)

        self._direction = QLabel(
            t("adult_mode.space_local") if local else t("adult_mode.space_cloud"))
        self._layout.addWidget(self._direction)

        self._add_list("characters", t("adult_mode.space_characters"), [str(item) for item in characters])
        self._add_list("worlds", t("adult_mode.space_worlds"), [str(item) for item in worlds])
        self._add_list("sessions", t("adult_mode.space_sessions"), [str(item) for item in sessions])
        self._add_list("memories", t("adult_mode.space_memories"),
                       [self._memory_line(item) for item in memories])

        row = QHBoxLayout()
        for label, handler in ((t("adult_mode.space_lock"), self._lock_clicked),
                               (t("adult_mode.space_leave"), self._leave_clicked)):
            button = QPushButton(label)
            button.clicked.connect(handler)
            row.addWidget(button)
            self._buttons.append(button)
        self._layout.addLayout(row)

    def _add_list(self, name: str, heading: str, rows) -> None:
        label = QLabel(heading)
        listing = QListWidget()
        listing.addItems(rows)
        self._layout.addWidget(label)
        self._layout.addWidget(listing)
        self._lists[name] = listing

    @staticmethod
    def _memory_line(item) -> str:
        if isinstance(item, dict):
            scope = item.get("scope", "")
            text = item.get("text", "")
            return f"{scope}: {text}" if scope else str(text)
        return str(item)

    def _lock_clicked(self) -> None:
        if callable(self._on_lock):
            self._on_lock()

    def _leave_clicked(self) -> None:
        if callable(self._on_leave):
            self._on_leave()

    # -- what the screen is showing, for the caller and for a test -------------
    def lists(self) -> dict:
        return {name: [widget.item(index).text() for index in range(widget.count())]
                for name, widget in self._lists.items()}

    def direction(self) -> str:
        return self._direction.text() if hasattr(self, "_direction") else ""

    def state(self) -> str:
        return self._state.text() if hasattr(self, "_state") else ""
