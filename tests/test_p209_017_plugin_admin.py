"""Plugins can be installed, switched on, switched off and taken out from the interface.

core.plugin_manager could do all four and never deleted anything - a removed plugin's folder goes to
old/ and its data stays. No screen could reach it, so the app could only show what happened to be in
the plugins folder.

This suite holds the screen and the rule behind its buttons: which of enable, disable and remove
makes sense for a plugin, and why not, is decided in core.plugin_manager.actions_for rather than in
the screen - so most of this runs on a machine with no Qt at all.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import plugin_manager, plugin_sdk

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; plugin-admin-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def a_plugin(root: Path) -> Path:
    """A real plugin folder, written by the SDK's own scaffold so it passes validation."""
    folder = root / "example_plugin"
    plugin_sdk.scaffold(folder, name="example_plugin",
                        description="An example plugin, used to prove the admin screen works.")
    return folder


class RuleTests(unittest.TestCase):
    """Which buttons make sense, and why not - with no Qt involved."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.entry = plugin_manager.install(self.state, a_plugin(self.root / "source"))

    def test_a_fresh_plugin_can_be_switched_on_and_removed_but_not_switched_off(self):
        allowed = plugin_manager.actions_for(self.entry)
        self.assertTrue(allowed["enable"]["allowed"])
        self.assertFalse(allowed["disable"]["allowed"])
        self.assertTrue(allowed["remove"]["allowed"])
        self.assertIn("not switched on", allowed["disable"]["reason"])

    def test_a_plugin_that_is_on_can_be_switched_off_but_not_on_again(self):
        plugin_manager.enable(self.state, self.entry["name"])
        allowed = plugin_manager.actions_for(plugin_manager.installed(self.state)[0])
        self.assertFalse(allowed["enable"]["allowed"])
        self.assertTrue(allowed["disable"]["allowed"])
        self.assertIn("already switched on", allowed["enable"]["reason"])

    def test_a_removed_plugin_says_so_instead_of_offering_remove_again(self):
        plugin_manager.remove(self.state, self.entry["name"])
        allowed = plugin_manager.actions_for(plugin_manager.installed(self.state)[0])
        self.assertFalse(allowed["remove"]["allowed"])
        self.assertFalse(allowed["enable"]["allowed"])
        self.assertIn("old/", allowed["remove"]["reason"])

    def test_a_plugin_whose_files_are_gone_cannot_be_switched_on(self):
        allowed = plugin_manager.actions_for(dict(self.entry, folder=str(self.root / "nowhere")))
        self.assertFalse(allowed["enable"]["allowed"])
        self.assertIn("not on this machine", allowed["enable"]["reason"])

    def test_removing_moves_the_folder_and_keeps_the_data(self):
        result = plugin_manager.remove(self.state, self.entry["name"])
        self.assertTrue(Path(result["moved_to"]).is_dir())
        self.assertTrue(Path(result["data_kept"]).is_dir())
        self.assertFalse(Path(result["folder"]).exists())


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    """The screen lists what is installed, offers only what makes sense, and says when to restart."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.entry = plugin_manager.install(self.state, a_plugin(self.root / "source"))

    def screen(self):
        from gui.plugin_admin_screen import PluginAdminScreen

        qt_app()
        return PluginAdminScreen(state_dir=self.state)

    def test_the_screen_lists_the_plugin_and_offers_to_switch_it_on(self):
        screen = self.screen()
        try:
            self.assertEqual(screen.refresh()["count"], 1)
            self.assertIn(self.entry["name"], self._text(screen))
        finally:
            screen.close()

    def test_switching_on_from_the_screen_reaches_the_registry_and_says_restart(self):
        screen = self.screen()
        try:
            screen._act("enable", self.entry["name"])
            self.assertTrue(plugin_manager.installed(self.state)[0]["enabled"])
            self.assertIn("restart", screen._log.toPlainText().lower())
        finally:
            screen.close()

    def test_removing_from_the_screen_moves_the_folder_and_says_where(self):
        screen = self.screen()
        try:
            screen._act("remove", self.entry["name"])
            moved = plugin_manager.installed(self.state)[0]["moved_to"]
            self.assertIn("old/", screen._log.toPlainText())
            self.assertTrue(Path(moved).is_dir())
        finally:
            screen.close()

    def test_an_empty_registry_says_so_instead_of_showing_nothing(self):
        from gui.plugin_admin_screen import PluginAdminScreen

        qt_app()
        empty = self.root / "empty-state"
        screen = PluginAdminScreen(state_dir=empty)
        try:
            self.assertIn("No plugins", self._text(screen))
        finally:
            screen.close()

    @staticmethod
    def _text(screen) -> str:
        from PyQt6.QtWidgets import QLabel

        return " | ".join(child.text() for child in screen.findChildren(QLabel))


if __name__ == "__main__":
    unittest.main()
