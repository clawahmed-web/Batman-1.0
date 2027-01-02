"""P208.90: exercise the resource-permission Qt surface against the real broker/store."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QLabel, QPushButton
from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager
from core.resource_permission_requests import ResourcePermissionBroker
from gui.overlays import ResourcePermissionBanner, ResourcePermissionManagerOverlay

_APP = QApplication.instance() or QApplication(['batman-tests'])


class ResourcePermissionUiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manager = ResourceCapabilityManager(
            self.root / "grants.json", self.root / "audit.jsonl"
        )
        self.profile_patch = patch(
            "core.assistant_profiles.initialize_profiles", return_value=defaults()
        )
        self.profile_patch.start()
        self.addCleanup(self.profile_patch.stop)
        self.broker = ResourcePermissionBroker(self.manager)
        self.banner = None
        self.hidden = []

        def show(request_id, profile_id, resource_type, operation,
                 resource_id, title, detail, allow_always):
            self.banner = ResourcePermissionBanner(
                request_id, profile_id, resource_type, operation, resource_id,
                title, detail, allow_always,
            )
            self.banner.answered.connect(
                lambda rid, choice: self.broker.resolve(rid, choice)
            )
            self.banner.show()

        def hide():
            self.hidden.append(True)
            if self.banner is not None:
                self.banner.hide()

        self.broker.bind(show, hide)

    def tearDown(self):
        if self.banner is not None:
            self.banner.close()
            self.banner.deleteLater()

    def test_banner_once_click_reaches_real_broker_and_runs_exact_request_once(self):
        completed = threading.Event()
        calls = []
        target = str(self.root / "exact-report.txt")
        status = self.broker.request(
            "jarvis", "file", "read", target, "Read report",
            "Read only this exact report.", run=lambda: calls.append(target) or "read",
            report=lambda result: completed.set(),
        )
        self.assertEqual(status, "approval_pending")
        self.assertIsNotNone(self.banner)
        identity = next(
            label for label in self.banner.findChildren(QLabel)
            if label.accessibleName() == "Exact resource identity"
        )
        self.assertEqual(identity.text(), str(Path(target).resolve()))
        self.assertIn("JARVIS", next(
            label for label in self.banner.findChildren(QLabel)
            if label.accessibleName() == "Resource permission scope"
        ).text())
        allow = self.banner.findChild(QPushButton, "resourcePermissionAllowOnce")
        allow.click()
        allow.click()  # stale duplicate UI signal must not replay the operation
        self.assertTrue(completed.wait(2))
        self.assertEqual(calls, [target])
        self.assertEqual(self.manager.list_grants(), [])
        self.assertTrue(self.hidden)

    def test_banner_always_allow_creates_exact_grant_and_manager_revokes_it(self):
        target = str(self.root / "persistent-report.txt")
        self.broker.request(
            "jarvis", "file", "read", target, "Read persistent report",
            "Allow this exact report to be read in future.", run=lambda: "read",
        )
        self.assertIsNotNone(
            self.banner.findChild(QPushButton, "resourcePermissionAlwaysAllow")
        )
        self.banner.findChild(QPushButton, "resourcePermissionAlwaysAllow").click()
        self.assertTrue(
            self.manager.authorize("jarvis", "file", "read", target)
        )

        with patch(
            "core.resource_permission_requests.list_grants",
            side_effect=self.manager.list_grants,
        ), patch(
            "core.resource_permission_requests.revoke_grant",
            side_effect=self.manager.revoke,
        ):
            overlay = ResourcePermissionManagerOverlay()
            self.addCleanup(overlay.deleteLater)
            self.assertEqual(len(self.manager.list_grants("jarvis")), 1)
            identity = next(
                label for label in overlay.findChildren(QLabel)
                if label.accessibleName() == "Exact resource identity 1"
            )
            self.assertEqual(identity.text(), str(Path(target).resolve()))
            revoke = overlay.findChild(QPushButton, "resourcePermissionRevokeGrant")
            self.assertIsNotNone(revoke)
            revoke.click()
            self.assertEqual(self.manager.list_grants("jarvis"), [])
            self.assertFalse(
                self.manager.authorize("jarvis", "file", "read", target)
            )
            self.assertIn("revoked", overlay.status_label.text().casefold())

    def test_banner_close_denies_and_never_creates_a_grant(self):
        cancelled = threading.Event()
        ran = threading.Event()
        target = str(self.root / "close-denied.txt")
        self.broker.request(
            "jarvis", "file", "read", target, "Read close-denied file",
            "Closing this prompt is a denial.", run=ran.set,
            on_cancel=cancelled.set,
        )
        self.banner.close()
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(ran.is_set())
        self.assertEqual(self.manager.list_grants(), [])

    def test_resource_manager_fails_closed_when_grant_store_cannot_be_read(self):
        with patch(
            "core.resource_permission_requests.list_grants",
            side_effect=ValueError("corrupt grant store"),
        ):
            overlay = ResourcePermissionManagerOverlay()
            self.addCleanup(overlay.deleteLater)
            self.assertIn("could not be safely read", overlay.status_label.text())
            self.assertEqual(
                overlay.status_label.accessibleDescription(),
                overlay.status_label.text(),
            )
            self.assertEqual(
                overlay.findChildren(QPushButton, "resourcePermissionRevokeGrant"),
                [],
            )


if __name__ == "__main__":
    unittest.main()
