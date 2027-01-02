"""A standing grant can be seen and taken back from the screen, and the screen cannot grant.

core.resource_capabilities keeps exact-resource grants per assistant and can list and revoke them;
nothing in the interface showed either. This screen lists every grant in the terms it was granted
in and revokes one on request.

Two rules are held: revoking really removes it from the store (checked by asking the manager again,
not by reading the list the screen drew), and the screen offers no way to grant - granting answers a
request, and it belongs where the request is shown.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import resource_capabilities

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; permissions installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class GrantsOnTheScreen(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.permissions_screen import PermissionsScreen
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.manager = resource_capabilities.ResourceCapabilityManager(
            self.base / "resource_capabilities.json")
        self.screen = PermissionsScreen(manager=self.manager)

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def grant(self, resource_id, *, profile="alfred", resource_type="folder", operation="list"):
        self.manager.approve_always(profile, resource_type, operation, resource_id)
        return self.screen.refresh()

    def test_nothing_granted_says_so_instead_of_showing_an_empty_list(self):
        self.assertEqual(self.screen.refresh(), 0)
        self.assertIn("Nothing has been granted", self.screen._list.item(0).text())
        self.assertFalse(self.screen._revoke.isEnabled())

    def test_a_grant_is_listed_in_the_terms_it_was_granted_in(self):
        folder = self.base / "notes"
        folder.mkdir()
        count = self.grant(str(folder))

        self.assertEqual(count, 1)
        line = self.screen._list.item(0).text()
        self.assertIn("alfred", line)
        self.assertIn("folder", line)
        self.assertIn("list", line)
        # The manager stores the resolved path, and on Windows a temp folder can be handed in
        # through its short name (RUNNER~1) while it resolves to the long one.
        self.assertIn(str(folder.resolve()), line)
        self.assertIn(folder.name, line)

    def test_revoking_removes_it_from_the_store_not_only_from_the_list(self):
        folder = self.base / "notes"
        folder.mkdir()
        self.grant(str(folder))
        self.screen._list.setCurrentRow(0)

        result = self.screen.revoke_selected()

        self.assertTrue(result["ok"], result)
        self.assertEqual(self.manager.list_grants(), [], "the grant is still in the store")
        self.assertIn("Revoked", self.screen.detail())

    def test_revoking_with_nothing_selected_says_so_and_changes_nothing(self):
        folder = self.base / "notes"
        folder.mkdir()
        self.grant(str(folder))

        result = self.screen.revoke_selected()

        self.assertFalse(result["ok"])
        self.assertIn("Pick a grant", self.screen.detail())
        self.assertEqual(len(self.manager.list_grants()), 1)

    def test_the_screen_has_no_button_that_grants_anything(self):
        from PyQt6.QtWidgets import QPushButton

        verbs = ("GRANT", "ALLOW", "APPROVE", "PERMIT")
        for button in self.screen.findChildren(QPushButton):
            text = button.text().strip().upper()
            self.assertFalse(text.startswith(verbs), f"this button grants: {text!r}")


if __name__ == "__main__":
    unittest.main()
