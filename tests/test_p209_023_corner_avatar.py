"""The character itself shrinks into the corner, and comes back exactly where it was.

Ahmed's ask is literal: the avatar shrinks and sits in the corner while the results are open, not a
copy of the character in a corner window while the big one stays where it was. These tests hold the
move and the return: the same widget, the same position in the stack, the same geometry.

The move is core-free and needs Qt, so this suite skips where PyQt6 is missing.
"""
from __future__ import annotations

import importlib.util
import unittest

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; corner-avatar-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class MoveTests(unittest.TestCase):
    def setUp(self):
        qt_app()

    def stack_with_avatar(self):
        from PyQt6.QtWidgets import QLabel, QStackedWidget, QWidget

        stack = QStackedWidget()
        stack.addWidget(QWidget())                       # something else, index 0
        avatar = QLabel("avatar")
        avatar.setFixedSize(400, 300)
        stack.addWidget(avatar)                          # the avatar sits at index 1
        stack.setCurrentWidget(avatar)
        return stack, avatar

    def test_the_avatar_leaves_the_stack_and_keeps_what_it_needs_to_come_back(self):
        from gui.avatar_corner import AvatarCorner

        stack, avatar = self.stack_with_avatar()
        corner = AvatarCorner(avatar)
        self.assertTrue(corner.detach())
        self.assertTrue(corner.active)
        self.assertEqual(stack.indexOf(avatar), -1)

    def test_it_goes_back_to_the_same_place_in_the_stack_and_the_same_size(self):
        from gui.avatar_corner import AvatarCorner

        stack, avatar = self.stack_with_avatar()
        before = avatar.geometry()
        corner = AvatarCorner(avatar)
        corner.detach()
        avatar.setFixedSize(170, 170)
        self.assertTrue(corner.restore())
        self.assertEqual(stack.indexOf(avatar), 1)
        self.assertIs(stack.currentWidget(), avatar)
        self.assertEqual(avatar.geometry(), before)
        self.assertFalse(corner.active)

    def test_a_second_move_without_a_restore_is_refused(self):
        from gui.avatar_corner import AvatarCorner

        _stack, avatar = self.stack_with_avatar()
        corner = AvatarCorner(avatar)
        self.assertTrue(corner.detach())
        self.assertFalse(corner.detach())

    def test_an_avatar_with_no_parent_is_refused_rather_than_lost(self):
        from PyQt6.QtWidgets import QLabel

        from gui.avatar_corner import AvatarCorner

        corner = AvatarCorner(QLabel("orphan"))
        self.assertFalse(corner.detach())
        self.assertFalse(corner.restore())

    def test_no_avatar_at_all_is_refused(self):
        from gui.avatar_corner import AvatarCorner

        self.assertFalse(AvatarCorner(None).detach())


@NEEDS_QT
class CornerWindowTests(unittest.TestCase):
    """The corner window shows the real widget when it is given one, and a picture when not."""

    def test_the_real_avatar_is_hosted_in_the_corner(self):
        from PyQt6.QtWidgets import QLabel

        from gui.corner_companion import CornerCompanion

        qt_app()
        avatar = QLabel("avatar")
        window = CornerCompanion(character="ALFRED", avatar=avatar,
                                 pages=[{"title": "a result", "text": "text"}])
        try:
            self.assertTrue(window.showing_real_avatar())
            self.assertIs(avatar.parentWidget(), window._corner)
        finally:
            window.close()

    def test_without_an_avatar_it_falls_back_to_a_picture_and_says_so(self):
        from gui.corner_companion import CornerCompanion

        qt_app()
        window = CornerCompanion(character="ALFRED", picture="",
                                 pages=[{"title": "a result", "text": "text"}])
        try:
            self.assertFalse(window.showing_real_avatar())
        finally:
            window.close()


if __name__ == "__main__":
    unittest.main()
