"""P208.91: broker teardown, queued prompt lifecycle, timeout and revocation tests."""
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

from PyQt6.QtWidgets import QApplication, QPushButton
from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager
from core.resource_permission_requests import ResourcePermissionBroker
from gui.overlays import ResourcePermissionBanner

_APP = QApplication.instance() or QApplication(['batman-tests'])


class ManualTimer:
    def __init__(self, interval, function, args=()):
        self.interval = interval
        self.function = function
        self.args = args
        self.daemon = False
        self.started = False
        self.cancelled = False

    def start(self):
        self.started = True

    def cancel(self):
        self.cancelled = True

    def fire(self):
        if self.started and not self.cancelled:
            self.function(*self.args)


class BrokerLifecycleUiIntegrationTests(unittest.TestCase):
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
        self.banners = []
        self.hidden = []
        self.broker = ResourcePermissionBroker(
            self.manager, timer_factory=ManualTimer
        )

        def show(request_id, profile_id, resource_type, operation,
                 resource_id, title, detail, allow_always):
            banner = ResourcePermissionBanner(
                request_id, profile_id, resource_type, operation, resource_id,
                title, detail, allow_always,
            )
            banner.answered.connect(
                lambda rid, choice: self.broker.resolve(rid, choice)
            )
            banner.show()
            self.banners.append(banner)

        def hide():
            self.hidden.append(True)
            if self.banners:
                self.banners[-1].hide()

        self.broker.bind(show, hide)

    def tearDown(self):
        for banner in self.banners:
            banner.hide()
            banner.deleteLater()

    def request(self, name, *, run, on_cancel=None):
        return self.broker.request(
            "jarvis", "file", "read", str(self.root / name),
            f"Read {name}", f"Review exact resource {name}.",
            run=run, on_cancel=on_cancel,
        )

    def test_queued_request_cannot_be_approved_until_its_banner_is_visible(self):
        first_cancelled = threading.Event()
        second_completed = threading.Event()
        first_status = self.request(
            "first.txt", run=lambda: "must not run",
            on_cancel=first_cancelled.set,
        )
        first_id = self.broker.pending_request_id()
        second_status = self.request(
            "second.txt", run=second_completed.set,
        )
        second_id = next(
            key for key in self.broker._pending if key != first_id
        )
        self.assertEqual(first_status, "approval_pending")
        self.assertEqual(second_status, "approval_pending")
        self.assertEqual(self.broker.request_state(second_id), "queued")
        self.assertEqual(len(self.banners), 1)
        self.assertFalse(self.broker.resolve(second_id, "once"))
        self.assertEqual(len(self.banners), 1)

        self.assertTrue(self.broker.resolve(first_id, "deny"))
        self.assertTrue(first_cancelled.wait(1))
        self.assertEqual(self.broker.pending_request_id(), second_id)
        self.assertEqual(len(self.banners), 2)
        self.banners[-1].findChild(
            QPushButton, "resourcePermissionAllowOnce"
        ).click()
        self.assertTrue(second_completed.wait(2))
        self.assertEqual(self.broker.request_state(second_id), "none")

    def test_unbind_hides_prompt_and_cancels_active_and_queued_work(self):
        active_cancelled = threading.Event()
        queued_cancelled = threading.Event()
        active_ran = threading.Event()
        queued_ran = threading.Event()
        self.request(
            "active.txt", run=active_ran.set,
            on_cancel=active_cancelled.set,
        )
        active_id = self.broker.pending_request_id()
        self.request(
            "queued.txt", run=queued_ran.set,
            on_cancel=queued_cancelled.set,
        )
        queued_id = next(
            key for key in self.broker._pending if key != active_id
        )
        active_timer = self.broker._timers[active_id]
        queued_timer = self.broker._timers[queued_id]

        self.broker.unbind()

        self.assertTrue(active_cancelled.wait(1))
        self.assertTrue(queued_cancelled.wait(1))
        self.assertFalse(active_ran.is_set())
        self.assertFalse(queued_ran.is_set())
        self.assertEqual(self.broker.request_state(active_id), "none")
        self.assertEqual(self.broker.request_state(queued_id), "none")
        self.assertTrue(active_timer.cancelled)
        self.assertTrue(queued_timer.cancelled)
        self.assertTrue(self.hidden)
        self.assertFalse(self.banners[0].isVisible())
        self.assertEqual(self.manager.list_grants(), [])

    def test_timeout_hides_banner_and_releases_operation_without_approval(self):
        cancelled = threading.Event()
        ran = threading.Event()
        self.request("timeout.txt", run=ran.set, on_cancel=cancelled.set)
        request_id = self.broker.pending_request_id()
        timer = self.broker._timers[request_id]
        self.assertTrue(timer.started)
        timer.fire()
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(ran.is_set())
        self.assertEqual(self.broker.pending_request_id(), "")
        self.assertTrue(timer.cancelled)
        self.assertTrue(self.hidden)
        self.assertFalse(self.banners[0].isVisible())
        self.assertEqual(self.manager.list_grants(), [])

    def test_revoked_persistent_grant_does_not_bypass_next_prompt(self):
        target = str(self.root / "revoked.txt")
        self.manager.approve_always("jarvis", "file", "read", target)
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", target))
        self.assertTrue(self.manager.revoke("jarvis", "file", "read", target))
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", target))

        ran = threading.Event()
        status = self.broker.request(
            "jarvis", "file", "read", target, "Read revoked target",
            "A revoked grant must require fresh human approval.",
            run=ran.set,
        )
        self.assertEqual(status, "approval_pending")
        self.assertEqual(self.broker.request_state(self.broker.pending_request_id()), "active")
        self.assertEqual(len(self.banners), 1)
        self.assertFalse(ran.is_set())
        self.broker.cancel(self.broker.pending_request_id())


if __name__ == "__main__":
    unittest.main()
