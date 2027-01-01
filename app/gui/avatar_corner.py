"""The avatar itself, moved into the corner window and put back exactly where it was.

Ahmed asked for the character to shrink and sit in the corner while the results are open - not for
a small copy of the character to appear in a corner window while the big one stays where it was. So
the real avatar widget is moved: taken out of the HUD stack, mounted small in the always-on-top
corner window, and put back - same widget, same renderer, same state, same place - when the results
close.

Two things this refuses to do:

* it will not move an avatar it cannot put back: the parent, the position in the stack and the
  geometry are recorded before anything is touched, and ``restore`` uses only those;
* it will not guess: if there is no avatar, or it has no parent to return to, ``detach`` says no and
  the caller keeps the corner window's own picture instead.
"""
from __future__ import annotations

from PyQt6.QtCore import QPoint, QRect
from PyQt6.QtWidgets import QStackedWidget


class AvatarCorner:
    """One avatar, moved into a corner and restored. One move at a time."""

    def __init__(self, avatar):
        self._avatar = avatar
        self._parent = None
        self._index = -1
        self._geometry = None
        self._minimum = None
        self._maximum = None
        self._policy = None
        self._was_visible = False

    @property
    def avatar(self):
        """The widget this holds - the caller mounts it in the corner window."""
        return self._avatar

    @property
    def active(self) -> bool:
        return self._parent is not None

    def detach(self) -> bool:
        """Take the avatar out of where it lives, ready to be mounted in the corner."""
        avatar = self._avatar
        if avatar is None or self.active:
            return False
        parent = avatar.parentWidget()
        if parent is None:
            return False
        self._parent = parent
        self._index = parent.indexOf(avatar) if isinstance(parent, QStackedWidget) else -1
        self._geometry = QRect(avatar.geometry())
        # The corner window fixes the avatar's size, so the size it is allowed to have has to come
        # back too - otherwise "restored" would mean a 170-pixel avatar in the middle of the HUD.
        self._minimum = avatar.minimumSize()
        self._maximum = avatar.maximumSize()
        self._policy = avatar.sizePolicy()
        self._was_visible = avatar.isVisible()
        if isinstance(parent, QStackedWidget):
            parent.removeWidget(avatar)
        else:
            avatar.setParent(None)
        return True

    def restore(self) -> bool:
        """Put the avatar back exactly where it came from."""
        if not self.active:
            return False
        avatar, parent = self._avatar, self._parent
        self._parent = None
        if isinstance(parent, QStackedWidget):
            parent.insertWidget(self._index if self._index >= 0 else 0, avatar)
            parent.setCurrentWidget(avatar)
        else:
            avatar.setParent(parent)
        avatar.setMinimumSize(self._minimum)
        avatar.setMaximumSize(self._maximum)
        avatar.setSizePolicy(self._policy)
        avatar.setGeometry(self._geometry)
        if self._was_visible:
            avatar.show()
        return True
