"""P208.86: real Qt grant manager shows and revokes exact resource permissions."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QLabel, QPushButton
from gui.overlays import ResourcePermissionManagerOverlay
from core.assistant_profiles import defaults

_APP = QApplication.instance() or QApplication(['batman-tests'])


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
            self.assertIn("revoked", overlay.status_label.text().casefold())
            labels = [label.text().lower() for label in overlay.findChildren(QLabel)]
            self.assertTrue(any("no persistent" in label for label in labels))
            self.assertTrue(any("temporary approvals" in label for label in labels))

    def test_manager_shows_assistant_display_name_and_stable_profile_id(self):
        grant = {
            "profile": "jarvis",
            "resource_type": "file",
            "operation": "read",
            "resource_id": "/tmp/visible-name.txt",
            "created": "2026-12-23T00:00:00+00:00",
        }
        with patch("core.resource_permission_requests.list_grants", return_value=[grant]), \
             patch("core.assistant_profiles.initialize_profiles", return_value=defaults()):
            overlay = ResourcePermissionManagerOverlay()
            self.addCleanup(overlay.deleteLater)
            scope = next(
                label for label in overlay.findChildren(QLabel)
                if label.accessibleName() == "Resource grant scope 1"
            )
            self.assertIn(defaults()["jarvis"].display_name, scope.text())
            self.assertIn("(jarvis)", scope.text())
            self.assertIn("FILE / READ", scope.text())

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
            labels = [label.text().lower() for label in overlay.findChildren(QLabel)]
            self.assertTrue(any("no persistent" in label for label in labels))
            self.assertTrue(any("temporary approvals" in label for label in labels))

    def test_manager_overlay_never_reads_or_mutates_p030_data_sharing_permissions(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "app/gui/overlays.py").read_text(
            encoding="utf-8"
        )
        start = source.index("class ResourcePermissionManagerOverlay")
        end = source.index("class AudioDeviceOverlay", start)
        manager_source = source[start:end]
        self.assertNotIn("core.permissions", manager_source)
        self.assertIn("core.resource_permission_requests import list_grants", manager_source)
        self.assertIn("core.resource_permission_requests import revoke_grant", manager_source)

    def test_quick_drawer_has_separate_resource_access_entry_point(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "app/gui/window.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('QPushButton("DEVICE ACCESS")', source)
        self.assertIn("resourcePermissionManagerButton", source)
        self.assertIn("def _open_resource_permission_manager", source)
        self.assertIn("ResourcePermissionManagerOverlay(parent=cw)", source)
        self.assertIn('"PermissionManagerOverlay", "ResourcePermissionBanner"', source)
        self.assertIn('"ResourcePermissionManagerOverlay"', source)


if __name__ == "__main__":
    unittest.main()
