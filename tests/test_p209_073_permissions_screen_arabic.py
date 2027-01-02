"""The permissions screen in Arabic: the grants, the revoke button, and what revoking answered.

The screen shows every standing grant and lets one be taken back. It was English end to end: the
head, the list's accessible name, the revoke button and its description, the four things revoking
can answer, and the empty-list line.
"""
from __future__ import annotations

import importlib.util
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def english_sentences(text):
    words = []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            words.append(word)
    if not words:
        return []
    if not _ARABIC.search(text or ""):
        return [" ".join(words)] if len(words) >= 2 else []
    run, found = [], []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            run.append(word)
            continue
        if len(run) >= 3:
            found.append(" ".join(run))
        run = []
    if len(run) >= 3:
        found.append(" ".join(run))
    return found


def everything_shown(screen):
    from PyQt6.QtWidgets import QListWidget, QWidget

    texts = [screen.windowTitle()]
    for widget in screen.findChildren(QWidget):
        for text in (widget.accessibleName(), widget.accessibleDescription()):
            if text:
                texts.append(text)
        if callable(getattr(widget, "text", None)):
            try:
                value = widget.text()
            except TypeError:
                value = ""
            if isinstance(value, str) and value:
                texts.append(value)
        if callable(getattr(widget, "document", None)):
            try:
                texts.append(widget.toPlainText())
            except Exception:                      # noqa: BLE001
                pass
    for listing in screen.findChildren(QListWidget):
        for row in range(listing.count()):
            texts.append(listing.item(row).text())
    return texts


class AStore:
    """A grant store the test owns: one grant, or none, and a revoke that answers."""

    def __init__(self, grants=None, answer=True, refuse=None):
        self._grants = list(grants or [])
        self._answer = answer
        self._refuse = refuse

    def list_grants(self):
        if self._refuse:
            raise RuntimeError(self._refuse)
        return list(self._grants)

    def revoke(self, profile, resource_type, operation, resource_id):
        if self._refuse:
            raise RuntimeError(self._refuse)
        if not self._answer:
            return False
        self._grants = [g for g in self._grants
                        if (g["profile"], g["resource_id"]) != (profile, resource_id)]
        return True


ONE_GRANT = [{"profile": "work", "resource_type": "file", "operation": "read",
              "resource_id": "/tmp/notes.txt"}]


def a_screen(language, manager=None):
    from gui.permissions_screen import PermissionsScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return PermissionsScreen(manager=manager or AStore(ONE_GRANT)), patcher


@NEEDS_QT
class ThePermissionsScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_head_is_arabic(self):
        from PyQt6.QtWidgets import QLabel

        heads = [label.text() for label in self.screen.findChildren(QLabel) if label.text()]
        self.assertTrue(heads)
        for text in heads:
            self.assertTrue(_ARABIC.search(text), f"this label is not Arabic: {text!r}")

    def test_every_accessible_name_and_description_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        missing += [widget.accessibleDescription() for widget in self.screen.findChildren(QWidget)
                    if widget.accessibleDescription()
                    and not _ARABIC.search(widget.accessibleDescription())]
        self.assertEqual(missing, [])

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class WhatRevokingAnswersIsArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, manager):
        screen, patcher = a_screen("ar", manager=manager)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def test_an_empty_list_says_so_in_arabic(self):
        screen = self.screen(AStore([]))
        self.assertEqual(screen._list.count(), 1)
        self.assertTrue(_ARABIC.search(screen._list.item(0).text()), screen._list.item(0).text())

    def test_picking_nothing_says_so_in_arabic(self):
        screen = self.screen(AStore(ONE_GRANT))
        screen.revoke_selected()
        self.assertTrue(_ARABIC.search(screen.detail()), screen.detail())

    def test_a_revoke_says_what_it_took_back_in_arabic(self):
        screen = self.screen(AStore(ONE_GRANT))
        screen._list.setCurrentRow(0)
        screen.revoke_selected()
        detail = screen.detail()
        self.assertTrue(_ARABIC.search(detail), detail)
        self.assertIn("/tmp/notes.txt", detail, "the resource is the fact; it must survive")

    def test_a_refused_revoke_says_so_in_arabic(self):
        screen = self.screen(AStore(ONE_GRANT, refuse="the store is locked"))
        screen._list.setCurrentRow(0)
        screen.revoke_selected()
        self.assertTrue(_ARABIC.search(screen.detail()), screen.detail())

    def test_a_grant_that_was_already_gone_says_so_in_arabic(self):
        screen = self.screen(AStore(ONE_GRANT, answer=False))
        screen._list.setCurrentRow(0)
        screen.revoke_selected()
        self.assertTrue(_ARABIC.search(screen.detail()), screen.detail())


@NEEDS_QT
class NoEnglishSentenceSurvivesInArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, manager):
        screen, patcher = a_screen("ar", manager=manager)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def assert_no_english(self, screen):
        offenders = []
        for text in everything_shown(screen):
            offenders.extend(english_sentences(text))
        self.assertEqual(offenders, [], f"English inside an Arabic screen: {offenders}")

    def test_the_screen_as_it_opens(self):
        self.assert_no_english(self.screen(AStore(ONE_GRANT)))

    def test_an_empty_screen(self):
        self.assert_no_english(self.screen(AStore([])))

    def test_after_a_revoke(self):
        screen = self.screen(AStore(ONE_GRANT))
        screen._list.setCurrentRow(0)
        screen.revoke_selected()
        self.assert_no_english(screen)


@NEEDS_QT
class TheListFitsWhatIsInIt(unittest.TestCase):
    """Three grants do not leave half a window of empty space; a long list stops and scrolls."""

    def setUp(self):
        self._kept = []

    def screen(self, manager):
        screen, patcher = a_screen("ar", manager=manager)
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self._kept.append(screen)
        screen.show()
        from PyQt6.QtWidgets import QApplication

        QApplication.processEvents()
        return screen

    def test_three_grants_leave_the_smallest_list(self):
        from PyQt6.QtWidgets import QApplication

        screen = self.screen(AStore(ONE_GRANT))
        QApplication.processEvents()
        self.assertEqual(screen._list.height(), screen.MIN_LIST)

    def test_many_grants_get_more_room_and_then_scroll(self):
        from PyQt6.QtWidgets import QApplication

        many = [dict(ONE_GRANT[0], resource_id=f"/tmp/file{number}.txt") for number in range(30)]
        screen = self.screen(AStore(many))
        QApplication.processEvents()
        self.assertGreater(screen._list.height(), 150)
        self.assertLessEqual(screen._list.height(), screen.MAX_LIST)
        self.assertGreater(screen._list.verticalScrollBar().maximum(), 0)


@NEEDS_QT
class TheTwoActionsDoNotLookAlike(unittest.TestCase):
    """Taking a grant back is the one act here; closing the window is not an act at all."""

    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_revoke_button_is_the_danger_one_and_close_is_quiet(self):
        from PyQt6.QtWidgets import QPushButton

        buttons = {button.objectName(): button.text() for button in self.screen.findChildren(QPushButton)}
        self.assertIn("danger", buttons)
        self.assertIn("quiet", buttons)
        self.assertEqual(buttons["danger"], self.screen._revoke.text())
        self.assertNotEqual(self.screen._revoke.styleSheet(), "",
                            "the act of the screen has no look of its own")
        quiet = [button for button in self.screen.findChildren(QPushButton)
                 if button.objectName() == "quiet"][0]
        self.assertNotEqual(quiet.styleSheet(), "")
        self.assertNotEqual(quiet.styleSheet(), self.screen._revoke.styleSheet())

    def test_the_two_buttons_do_not_share_a_look(self):
        from PyQt6.QtWidgets import QPushButton

        quiet = [button for button in self.screen.findChildren(QPushButton)
                 if button.objectName() == "quiet"]
        self.assertTrue(quiet)
        self.assertNotEqual(quiet[0].objectName(), self.screen._revoke.objectName())


@NEEDS_QT
class TheEnglishPermissionsScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_screen("en")
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "WHAT MAY BE TOUCHED")
        self.assertEqual(screen._revoke.text(), "REVOKE THE SELECTED GRANT")
        self.assertEqual(screen._list.accessibleName(), "Standing resource grants")
        screen._list.setCurrentRow(0)
        screen.revoke_selected()
        self.assertTrue(screen.detail().startswith("Revoked: read on /tmp/notes.txt for work."),
                        screen.detail())


if __name__ == "__main__":
    unittest.main()
