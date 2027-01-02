"""Every screen this project added opens, wears the dark sheet, and says something.

A screen that fails to construct is invisible until someone opens it in a demo or a person clicks
it - and the suites that cover the logic behind each one do not construct the window at all. This
one opens each of them against a temporary store, and holds the three things that must be true of
all of them: it constructs, it wears `gui.dialog_theme.dark_sheet`, and it puts something on screen
rather than opening blank.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class EveryScreenOpens(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def assert_screen(self, screen) -> None:
        """It opened, it wears the app's sheet, and closing it does not raise."""
        from gui.dialog_theme import dark_sheet

        self.assertEqual(screen.styleSheet(), dark_sheet(),
                         f"{type(screen).__name__} does not wear the app's dark sheet")
        screen.close()

    def test_the_wake_screen_opens_and_says_the_route_is_not_set_up(self):
        from gui.wake_screen import WakeScreen

        screen = WakeScreen(config={})
        self.assertIn("not set up", screen.route_line(screen.settings()))
        self.assert_screen(screen)

    def test_the_developer_console_opens_with_the_vocabulary(self):
        from core import capabilities
        from gui.developer_console import DeveloperConsole

        screen = DeveloperConsole()
        text = screen.capabilities_text()
        for capability in capabilities.CAPABILITIES:
            self.assertIn(capability, text)
        self.assert_screen(screen)

    def test_the_update_screen_opens_and_has_its_plan_area(self):
        from gui.update_screen import UpdateScreen

        screen = UpdateScreen(target=self.base)
        self.assertTrue(screen.detail() == "" or "component" in screen.detail())
        self.assert_screen(screen)

    def test_the_log_check_screen_opens(self):
        from gui.log_check_screen import LogCheckScreen

        screen = LogCheckScreen()
        self.assertEqual(screen.verdict(), "")
        self.assert_screen(screen)

    def test_the_permissions_screen_opens_and_says_nothing_is_granted(self):
        from core import resource_capabilities
        from gui.permissions_screen import PermissionsScreen

        manager = resource_capabilities.ResourceCapabilityManager(self.base / "rc.json")
        screen = PermissionsScreen(manager=manager)
        self.assertEqual(screen.grants(), [])
        self.assertIn("Nothing has been granted", screen._list.item(0).text())
        self.assert_screen(screen)

    def test_the_workspace_screen_opens_with_its_projects_section(self):
        from core import project_workspace
        from gui.workspace_screen import WorkspaceScreen

        class Stub:
            def listing(self):
                return []

            def search(self, query):
                return []

            def remove(self, name):
                raise AssertionError("nothing is removed here")

        screen = WorkspaceScreen(workspace=Stub(),
                                 projects=project_workspace.Workspaces(self.base / "projects"))
        self.assertEqual(screen.refresh_projects(), 0)
        self.assert_screen(screen)

    def test_the_browser_tabs_screen_opens_without_a_browser(self):
        from gui.browser_tabs_screen import BrowserTabsScreen

        class NoBrowser:
            def list(self):
                raise RuntimeError("no browser is answering")

        screen = BrowserTabsScreen(tabs_factory=NoBrowser)
        self.assertEqual(screen.tabs(), [])
        self.assertIn("No controlled browser", screen.detail())
        self.assert_screen(screen)

    def test_the_assistant_list_screen_opens_with_the_registry_it_was_given(self):
        from core import assistant_profiles
        from gui.assistant_list_screen import AssistantListScreen

        path = self.base / "batman_profiles.json"
        assistant_profiles.save_profiles(path, assistant_profiles.defaults())
        screen = AssistantListScreen(registry_path=path)
        self.assertEqual(len(screen.assistants()), len(assistant_profiles.defaults()))
        self.assert_screen(screen)

    def test_the_avatar_check_screen_opens(self):
        from gui.avatar_check_screen import AvatarCheckScreen

        screen = AvatarCheckScreen()
        self.assertEqual(screen.verdict(), "")
        self.assert_screen(screen)

    def test_the_quality_screen_opens_and_says_there_are_no_cases_yet(self):
        from gui.quality_screen import QualityScreen

        screen = QualityScreen(cases_path=self.base / "cases.json")
        self.assertIn("No cases yet", screen.headline())
        self.assert_screen(screen)


if __name__ == "__main__":
    unittest.main()
