"""P208.86: real Qt grant manager shows and revokes exact resource permissions."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication, QPushButton
from gui.overlays import ResourcePermissionManagerOverlay

_APP = QApplication.instance() or QApplication([])


class ResourcePermissionManagerUiTests(unittest.TestCase):
    def test_overlay_shows_exact_grant_and_revokes_only_that_entry(self):
        grant = {
            "profile": "jarvis",
            "resource_type": "file",
            "operation": "read",
            "resource_id": "/tmp/private-report.txt",
            "created": "2026-12-23T00:00:00+00:00",
        }
        state = {"grants": [dict(grant)]}
        revoked = []

        def list_grants():
            return [dict(row) for row in state["grants"]]

        def revoke(profile, resource_type, operation, resource_id):
            revoked.append((profile, resource_type, operation, resource_id))
            state["grants"] = []
            return True

        with patch("core.resource_permission_requests.list_grants", side_effect=list_grants), \
             patch("core.resource_permission_requests.revoke_grant", side_effect=revoke):
            overlay = ResourcePermissionManagerOverlay()
            self.addCleanup(overlay.deleteLater)
            self.assertEqual(
                overlay.accessibleName(),
                "Operating system resource permissions manager",
            )
            self.assertIsNotNone(
                overlay.findChild(QPushButton, "resourcePermissionRevokeGrant")
            )
            button = overlay.findChild(QPushButton, "resourcePermissionRevokeGrant")
            self.assertIn("jarvis", button.accessibleName().lower())
            button.click()
            QApplication.processEvents()
            self.assertEqual(
                revoked,
                [("jarvis", "file", "read", "/tmp/private-report.txt")],
            )
            self.assertIn("Revoked", overlay.status_label.text())
            self.assertIn("No persistent", overlay.rows_host.findChild(
                __import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel
            ).text())

    def test_corrupt_or_stale_store_shows_error_without_revoke_controls(self):
        with patch(
            "core.resource_permission_requests.list_grants",
            side_effect=ValueError("stale grant"),
        ), patch("core.resource_permission_requests.revoke_grant") as revoke:
            overlay = ResourcePermissionManagerOverlay()
            self.addCleanup(overlay.deleteLater)
            self.assertIn("could not be safely read", overlay.status_label.text())
            self.assertIsNone(
                overlay.findChild(QPushButton, "resourcePermissionRevokeGrant")
            )
            revoke.assert_not_called()

    def test_empty_store_explains_that_one_time_approvals_are_not_listed(self):
        with patch("core.resource_permission_requests.list_grants", return_value=[]):
            overlay = ResourcePermissionManagerOverlay()
            self.addCleanup(overlay.deleteLater)
            self.assertIn("No persistent", overlay.rows_host.findChild(
                __import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel
            ).text())
            self.assertIn("temporary approvals", overlay.findChild(
                __import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel
            ).text().lower() if overlay.findChild(
                __import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel
            ) else "")

    def test_quick_drawer_has_separate_resource_access_entry_point(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "app/gui/window.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('QPushButton("RESOURCE ACCESS")', source)
        self.assertIn("resourcePermissionManagerButton", source)
        self.assertIn("def _open_resource_permission_manager", source)
        self.assertIn("ResourcePermissionManagerOverlay(parent=cw)", source)
        self.assertIn('"PermissionManagerOverlay", "ResourcePermissionBanner"', source)
        self.assertIn('"ResourcePermissionManagerOverlay"', source)


if __name__ == "__main__":
    unittest.main()
