"""P208.89: exercise read-only file access through the real approval broker."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from core import resource_file_access as access
from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager
from core.resource_permission_requests import ResourcePermissionBroker


class FileAccessBrokerIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.profile_patch = patch(
            "core.assistant_profiles.initialize_profiles", return_value=defaults()
        )
        self.profile_patch.start()
        self.addCleanup(self.profile_patch.stop)
        self.identity_patch = patch(
            "core.resource_file_access.runtime_profile_id", return_value="jarvis"
        )
        self.identity_patch.start()
        self.addCleanup(self.identity_patch.stop)
        self.root_patch = patch.object(access, "_ALLOWED_ROOT", self.home)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.manager = ResourceCapabilityManager(
            self.root / "grants.json", self.root / "audit.jsonl"
        )
        self.shown = []
        self.hidden = []
        self.broker = ResourcePermissionBroker(self.manager)
        self.broker.bind(
            lambda *args: self.shown.append(args),
            lambda: self.hidden.append(True),
        )

    def test_approved_exact_file_read_runs_once_and_reports_result(self):
        if os.name == "nt":
            self.skipTest("Windows file I/O remains deliberately fail-closed in P208.88")
        target = self.home / "report.txt"
        target.write_text("approved content", encoding="utf-8")
        completed = threading.Event()
        results = []
        status = access.request_file_read(
            str(target), broker=self.broker,
            report=lambda value: (results.append(value), completed.set()),
        )
        self.assertEqual(status, "approval_pending")
        request_id = self.broker.pending_request_id()
        self.assertEqual(self.shown[-1][1], "jarvis")
        self.assertEqual(self.shown[-1][2:5], ("file", "read", str(target)))
        self.assertTrue(self.broker.resolve(request_id, "once"))
        self.assertTrue(completed.wait(2))
        self.assertEqual(results, ["approved content"])
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", str(target)))

    def test_denial_and_cancellation_never_execute_file_read(self):
        target = self.home / "private.txt"
        target.write_text("must remain unread", encoding="utf-8")
        cancelled = threading.Event()
        reports = []
        status = access.request_file_read(
            str(target), broker=self.broker,
            report=reports.append, on_cancel=cancelled.set,
        )
        self.assertEqual(status, "approval_pending")
        request_id = self.broker.pending_request_id()
        self.assertTrue(self.broker.resolve(request_id, "deny"))
        self.assertTrue(cancelled.wait(1))
        self.assertEqual(reports, [])

        cancelled.clear()
        status = access.request_file_read(
            str(target), broker=self.broker, on_cancel=cancelled.set,
        )
        self.assertEqual(status, "approval_pending")
        request_id = self.broker.pending_request_id()
        self.assertTrue(self.broker.cancel(request_id))
        self.assertTrue(cancelled.wait(1))
        self.assertEqual(self.manager.list_grants(), [])

    @unittest.skipIf(os.name == "nt", "Windows file I/O remains deliberately fail-closed in P208.88")
    def test_persistent_file_grant_isolated_between_assistant_profiles(self):
        target = self.home / "shared-name.txt"
        target.write_text("profile-scoped", encoding="utf-8")
        self.manager.approve_always("jarvis", "file", "read", str(target))
        completed = threading.Event()
        results = []
        status = access.request_file_read(
            str(target), broker=self.broker,
            report=lambda value: (results.append(value), completed.set()),
        )
        self.assertEqual(status, "allowed_by_grant")
        self.assertTrue(completed.wait(2))
        self.assertEqual(results, ["profile-scoped"])

        with patch(
            "core.resource_file_access.runtime_profile_id", return_value="edith"
        ):
            cancelled = threading.Event()
            status = access.request_file_read(
                str(target), broker=self.broker, on_cancel=cancelled.set,
            )
        self.assertEqual(status, "approval_pending")
        self.assertEqual(self.shown[-1][1], "edith")
        self.assertEqual(self.shown[-1][2:5], ("file", "read", str(target)))
        self.assertTrue(self.broker.cancel(self.broker.pending_request_id()))
        self.assertTrue(cancelled.wait(1))
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", str(target)))
        self.assertFalse(self.manager.authorize("edith", "file", "read", str(target)))


if __name__ == "__main__":
    unittest.main()
