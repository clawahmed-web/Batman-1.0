"""The plugin screen in Arabic: its buttons, its note, its rows, and what it says after an action.

The screen had three English buttons, an English note and English tooltips in an Arabic interface.
These tests hold it to the sentence table - including the words a screen reader hears, and the
sentences written into the log after a plugin is switched on or refused.
"""
from __future__ import annotations

import importlib.util
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import plugin_manager, plugin_sdk

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def a_plugin(root: Path) -> Path:
    folder = root / "example_plugin"
    plugin_sdk.scaffold(folder, name="example_plugin",
                        description="An example plugin, used to prove the admin screen works.")
    return folder


@NEEDS_QT
class ThePluginScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.entry = plugin_manager.install(self.state, a_plugin(self.root / "source"))
        patcher = patch("core.i18n.current", lambda: "ar")
        patcher.start()
        self.addCleanup(patcher.stop)
        from gui.plugin_admin_screen import PluginAdminScreen

        self.screen = PluginAdminScreen(state_dir=self.state)
        self.addCleanup(self.screen.close)

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_note_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._note.text()), self.screen._note.text())

    def test_the_log_has_an_arabic_name_for_a_screen_reader(self):
        self.assertTrue(_ARABIC.search(self.screen._log.accessibleName()))

    def test_the_row_speaks_arabic_to_a_screen_reader(self):
        from PyQt6.QtWidgets import QLabel

        names = [label.accessibleName() for label in self.screen.findChildren(QLabel)]
        self.assertTrue(any(_ARABIC.search(name) for name in names), names)

    def test_the_granted_tooltip_is_arabic(self):
        from PyQt6.QtWidgets import QLabel

        tips = [label.toolTip() for label in self.screen.findChildren(QLabel)]
        self.assertTrue(any(_ARABIC.search(tip) for tip in tips), tips)

    def test_switching_a_plugin_on_says_restart_in_arabic(self):
        self.screen._act("enable", self.entry["name"])
        said = self.screen._log.toPlainText()
        self.assertTrue(_ARABIC.search(said), said)
        self.assertNotIn("restart", said.lower())

    def test_a_refused_action_is_said_in_arabic(self):
        self.screen._act("remove", "no-such-plugin")
        said = self.screen._log.toPlainText()
        self.assertTrue(said.startswith("مرفوض"), said)


@NEEDS_QT
class AnEmptyArabicRegistry(unittest.TestCase):
    def test_an_empty_registry_says_so_in_arabic(self):
        qt_app()
        with patch("core.i18n.current", lambda: "ar"):
            from gui.plugin_admin_screen import PluginAdminScreen

            place = Path(tempfile.mkdtemp()) / "empty"
            screen = PluginAdminScreen(state_dir=place)
            try:
                from PyQt6.QtWidgets import QLabel

                words = " | ".join(label.text() for label in screen.findChildren(QLabel))
            finally:
                screen.close()
        self.assertIn("مفيش إضافات", words)


@NEEDS_QT
class TheEnglishScreenIsUnchanged(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        from gui.plugin_admin_screen import PluginAdminScreen

        self.screen = PluginAdminScreen(state_dir=Path(self.temp.name) / "state")
        self.addCleanup(self.screen.close)

    def test_the_close_button_is_still_the_english_word(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertIn("CLOSE", words)


if __name__ == "__main__":
    unittest.main()
