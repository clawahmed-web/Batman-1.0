"""P208.64 keyboard and accessible-name coverage for Assistant Asset Review."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from gui import profile_asset_review_dialog as ui


class AssistantAssetReviewAccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.inventory = patch.object(
            ui, "scan_profile_asset_inventory",
            return_value=SimpleNamespace(status="not_created", measured_bytes=None, entries=[]),
        )
        self.inventory.start()
        self.addCleanup(self.inventory.stop)
        self.dialog = ui.ProfileAssetReviewDialog(config_root=".")
        self.addCleanup(self.dialog.close)
        self.addCleanup(self.dialog.deleteLater)

    def test_dialog_and_actions_have_accessible_names_and_descriptions(self):
        self.assertTrue(self.dialog.accessibleName())
        self.assertTrue(self.dialog._list.accessibleName())
        self.assertTrue(self.dialog._list.accessibleDescription())
        controls = [
            self.dialog._export_persona,
            self.dialog._import_persona,
            self.dialog._export_avatar,
            self.dialog._import_avatar,
            self.dialog._restore_avatar,
            self.dialog._review_avatar_archive,
            self.dialog._refresh,
        ]
        for control in controls:
            with self.subTest(control=control.text()):
                self.assertTrue(control.accessibleName())
                self.assertTrue(control.accessibleDescription())

    def test_keyboard_tab_order_follows_visual_action_order(self):
        self.dialog.show()
        self.dialog._list.setFocus()
        self.app.processEvents()
        expected = [
            self.dialog._export_persona,
            self.dialog._import_persona,
            self.dialog._export_avatar,
            self.dialog._import_avatar,
            self.dialog._restore_avatar,
            self.dialog._review_avatar_archive,
            self.dialog._refresh,
        ]
        current = self.dialog._list
        for control in expected:
            QTest.keyClick(current, Qt.Key.Key_Tab)
            self.app.processEvents()
            self.assertIs(self.app.focusWidget(), control)
            current = control


if __name__ == "__main__":
    unittest.main()
