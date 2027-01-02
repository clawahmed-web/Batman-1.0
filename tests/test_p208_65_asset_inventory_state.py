"""P208.65 Assistant Asset Review inventory-state and refresh integration tests."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication

from gui import profile_asset_review_dialog as ui


class AssistantAssetInventoryStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config_root = Path(self.temp.name) / "config"
        self.dialog = ui.ProfileAssetReviewDialog(config_root=self.config_root)
        self.addCleanup(self.dialog.close)
        self.addCleanup(self.dialog.deleteLater)

    def test_not_created_inventory_is_read_only_and_does_not_create_config_root(self):
        result = SimpleNamespace(status="not_created", measured_bytes=0, entries=[])
        with patch.object(ui, "scan_profile_asset_inventory", return_value=result):
            self.dialog.refresh()

        self.assertEqual(self.dialog._list.count(), 0)
        self.assertIn("has not been created", self.dialog._summary.text())
        self.assertFalse(self.config_root.exists())

    def test_unavailable_inventory_clears_stale_rows_but_keeps_scoped_actions_available(self):
        self.dialog._list.addItem("stale previous inventory row")
        result = SimpleNamespace(status="unavailable", measured_bytes=None, entries=[])
        with patch.object(ui, "scan_profile_asset_inventory", return_value=result):
            self.dialog.refresh()

        self.assertEqual(self.dialog._list.count(), 0)
        self.assertIn("UNAVAILABLE", self.dialog._summary.text())
        for control in (
            self.dialog._export_persona,
            self.dialog._import_persona,
            self.dialog._export_avatar,
            self.dialog._import_avatar,
            self.dialog._restore_avatar,
            self.dialog._review_avatar_archive,
        ):
            self.assertTrue(control.isEnabled())

    def test_scan_exception_clears_stale_rows_and_explains_scoped_action_boundary(self):
        self.dialog._list.addItem("stale previous inventory row")
        with patch.object(
            ui, "scan_profile_asset_inventory",
            side_effect=OSError("configuration volume unavailable"),
        ):
            self.dialog.refresh()

        self.assertEqual(self.dialog._list.count(), 0)
        self.assertIn("configuration volume unavailable", self.dialog._summary.text())
        self.assertIn("domain-scoped", self.dialog._summary.text())

    def test_symbolic_link_inventory_entry_is_visible_but_explicitly_non_actionable(self):
        entry = SimpleNamespace(
            relative_path="avatars/models/jarvis/avatar.vrm",
            size_bytes=2048,
            symbolic_link=True,
        )
        result = SimpleNamespace(status="ready", measured_bytes=2048, entries=[entry])
        with patch.object(ui, "scan_profile_asset_inventory", return_value=result):
            self.dialog.refresh()

        self.assertEqual(self.dialog._list.count(), 1)
        item = self.dialog._list.item(0)
        self.assertIn("SYMBOLIC LINK — NOT ACTIONABLE", item.text())
        self.assertIn("avatars/models/jarvis/avatar.vrm", item.toolTip())
        self.assertIn("DOMAIN-SCOPED ASSET ACTIONS", self.dialog._summary.text())

    def test_refresh_replaces_previous_snapshot_instead_of_appending_rows(self):
        entries = [
            SimpleNamespace(relative_path="personas/one.json", size_bytes=100, symbolic_link=False),
            SimpleNamespace(relative_path="avatars/two.vrm", size_bytes=200, symbolic_link=False),
        ]
        first = SimpleNamespace(status="ready", measured_bytes=300, entries=entries)
        second = SimpleNamespace(
            status="ready", measured_bytes=100,
            entries=[SimpleNamespace(relative_path="personas/three.json", size_bytes=100, symbolic_link=False)],
        )
        with patch.object(ui, "scan_profile_asset_inventory", side_effect=[first, second]):
            self.dialog.refresh()
            self.assertEqual(self.dialog._list.count(), 2)
            self.dialog.refresh()

        self.assertEqual(self.dialog._list.count(), 1)
        self.assertIn("personas/three.json", self.dialog._list.item(0).text())

    def test_inventory_status_label_has_accessible_description(self):
        self.assertEqual(self.dialog._summary.accessibleName(), "Assistant asset inventory status")
        self.assertTrue(self.dialog._summary.accessibleDescription())


if __name__ == "__main__":
    unittest.main()
