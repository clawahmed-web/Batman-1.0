"""P208.86: separate persistent OS-resource grant manager UI."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager
from gui.overlays import ResourcePermissionManagerOverlay

_APP = QApplication.instance() or QApplication([])


class ResourcePermissionManagerUiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = root / "grants.json"
        self.manager = ResourceCapabilityManager(self.store, root / "audit.jsonl")
        self.profiles = defaults()
        self.profile_patch = patch(
            "core.assistant_profiles.initialize_profiles",
            return_value=self.profiles,
        )
        self.profile_patch.start()
        self.addCleanup(self.profile_patch.stop)

    def _overlay(self):
        overlay = ResourcePermissionManagerOverlay(capability_manager=self.manager)
        self.addCleanup(overlay.deleteLater)
        return overlay

    def test_manager_lists_exact_resource_identity_and_assistant_scope(self):
        target = self.store.parent / "private-report.txt"
        self.manager.approve_always("jarvis", "file", "read", str(target))
        overlay = self._overlay()
        self.assertEqual(
            overlay.accessibleName(),
            "Operating system resource permissions manager",
        )
        self.assertEqual(
            len(overlay.findChildren(QPushButton, "resourcePermissionRevokeGrant")),
            1,
        )
        labels = overlay.findChildren(QLabel)
        self.assertTrue(any("JARVIS" in label.text() and "FILE / READ" in label.text()
                            for label in labels))
        self.assertTrue(any(str(target.resolve()) == label.text() for label in labels))
        self.assertTrue(any(
            "assistant-to-assistant data-sharing permissions" in label.text()
            for label in labels
        ))

    def test_revoke_removes_only_the_selected_exact_grant(self):
        first = self.store.parent / "first.txt"
        second = self.store.parent / "second.txt"
        self.manager.approve_always("jarvis", "file", "read", str(first))
        self.manager.approve_always("edith", "folder", "list", str(second))
        overlay = self._overlay()
        buttons = overlay.findChildren(QPushButton, "resourcePermissionRevokeGrant")
        self.assertEqual(len(buttons), 2)
        buttons[0].click()
        _APP.processEvents()
        remaining = self.manager.list_grants()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["resource_id"], str(second.resolve()))
        self.assertEqual(remaining[0]["profile"], "edith")
        self.assertIn("Revoked", overlay._status_message)

    def test_corrupt_store_shows_error_and_never_rewrites_or_offers_revoke(self):
        original = b"{broken persistent grants"
        self.store.write_bytes(original)
        overlay = self._overlay()
        error = next(
            label for label in overlay.findChildren(QLabel)
            if label.accessibleName() == "Resource permission store unavailable"
        )
        self.assertIn("Access remains denied", error.text())
        self.assertEqual(
            overlay.findChildren(QPushButton, "resourcePermissionRevokeGrant"), []
        )
        self.assertEqual(self.store.read_bytes(), original)

    def test_stale_profile_store_is_not_presented_as_empty_or_repaired(self):
        original = json.dumps({
            "version": 1,
            "grants": [{
                "profile": "deleted-profile",
                "resource_type": "file",
                "operation": "read",
                "resource_id": str(self.store.parent / "stale.txt"),
                "created": "2026-12-23T00:00:00+00:00",
            }],
        }).encode("utf-8")
        self.store.write_bytes(original)
        overlay = self._overlay()
        error = next(
            label for label in overlay.findChildren(QLabel)
            if label.accessibleName() == "Resource permission store unavailable"
        )
        self.assertIn("No grants were changed", error.text())
        self.assertEqual(self.store.read_bytes(), original)

    def test_main_window_exposes_distinct_device_access_entry_point(self):
        window_path = Path(__file__).resolve().parents[1] / "app" / "gui" / "window.py"
        source = window_path.read_text(encoding="utf-8")
        self.assertIn("ResourcePermissionManagerOverlay,", source)
        self.assertIn('QPushButton("DEVICE ACCESS")', source)
        self.assertIn("resourcePermissionManagerButton", source)
        self.assertIn("self._open_resource_permission_manager", source)
        self.assertIn('"ResourcePermissionManagerOverlay"', source)
        self.assertIn("def _open_resource_permission_manager(self)", source)

    def test_manager_ui_is_separate_from_data_sharing_permission_manager(self):
        from pathlib import Path
        source = Path(__file__).resolve().parents[1] / "app" / "gui" / "overlays.py"
        text = source.read_text(encoding="utf-8")
        start = text.index("class ResourcePermissionManagerOverlay")
        end = text.index("class AudioDeviceOverlay", start)
        implementation = text[start:end]
        self.assertIn("core.resource_permission_requests import default_broker", implementation)
        self.assertNotIn("core.permissions", implementation)
        self.assertIn("This manager does not show assistant-to-assistant data-sharing permissions", implementation)


if __name__ == "__main__":
    unittest.main()
