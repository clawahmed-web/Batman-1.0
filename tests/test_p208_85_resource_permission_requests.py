"""P208.85: resource permission broker binds approval to exact visible request IDs."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager
from core.resource_permission_requests import ResourcePermissionBroker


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


class ResourcePermissionBrokerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.manager = ResourceCapabilityManager(root / "grants.json", root / "audit.jsonl")
        self.profiles = defaults()
        self.profile_patch = patch(
            "core.assistant_profiles.initialize_profiles",
            return_value=self.profiles,
        )
        self.profile_patch.start()
        self.addCleanup(self.profile_patch.stop)
        self.shown = []
        self.hidden = []
        self.broker = ResourcePermissionBroker(self.manager)
        self.broker.bind(
            show=lambda *args: self.shown.append(args),
            hide=lambda: self.hidden.append(True),
        )

    def test_once_approval_is_bound_to_visible_request_and_consumed(self):
        completed = threading.Event()
        results = []
        target = self.temp.name + "/private.txt"
        status = self.broker.request(
            "jarvis", "file", "read", target, "Read a file",
            "Review this exact file before reading it.",
            run=lambda: "read complete",
            report=lambda result: (results.append(result), completed.set()),
        )
        self.assertEqual(status, "approval_pending")
        request_id = self.broker.pending_request_id()
        self.assertEqual(self.broker.request_state(request_id), "active")
        self.assertEqual(self.shown[0][0], request_id)
        self.assertEqual(self.shown[0][4], str(Path(target).resolve()))
        self.assertTrue(self.broker.resolve(request_id, "once"))
        self.assertTrue(completed.wait(2))
        self.assertEqual(results, ["read complete"])
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", target))

    def test_always_is_available_only_for_policy_approved_read_scopes(self):
        target = self.temp.name + "/report.txt"
        status = self.broker.request(
            "jarvis", "file", "read", target, "Read report",
            "Read the selected report.", run=lambda: "ok",
        )
        request_id = self.broker.pending_request_id()
        self.assertEqual(status, "approval_pending")
        self.assertTrue(self.shown[-1][-1])
        self.assertTrue(self.broker.resolve(request_id, "always"))
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", target))

    def test_mutation_cannot_become_persistent_even_if_ui_sends_always(self):
        cancelled = threading.Event()
        target = self.temp.name + "/report.txt"
        self.broker.request(
            "jarvis", "file", "write", target, "Write report",
            "Replace the selected report.", run=lambda: "written",
            on_cancel=cancelled.set,
        )
        request_id = self.broker.pending_request_id()
        self.assertFalse(self.shown[-1][-1])
        self.assertTrue(self.broker.resolve(request_id, "always"))
        self.assertTrue(cancelled.wait(1))
        self.assertEqual(self.manager.list_grants(), [])

    def test_queued_request_cannot_be_approved_until_its_own_banner_is_visible(self):
        self.broker.request("jarvis", "file", "read", self.temp.name + "/a.txt",
                            "Read A", "Exact file A.", run=lambda: "A")
        first = self.broker.pending_request_id()
        self.broker.request("edith", "folder", "list", self.temp.name,
                            "List folder", "Exact folder.", run=lambda: "B")
        second = next(key for key in self.broker._pending if key != first)
        self.assertEqual(self.broker.request_state(second), "queued")
        self.assertFalse(self.broker.resolve(second, "once"))
        self.assertEqual(len(self.shown), 1)
        self.assertTrue(self.broker.resolve(first, "deny"))
        self.assertEqual(self.broker.pending_request_id(), second)
        self.assertEqual(len(self.shown), 2)

    def test_cancelling_active_request_promotes_next_and_never_runs_cancelled_work(self):
        first_ran = threading.Event()
        second_cancelled = threading.Event()
        self.broker.request("jarvis", "file", "read", self.temp.name + "/a.txt",
                            "Read A", "A.", run=first_ran.set)
        first = self.broker.pending_request_id()
        self.broker.request("edith", "file", "read", self.temp.name + "/b.txt",
                            "Read B", "B.", run=lambda: "B",
                            on_cancel=second_cancelled.set)
        second = next(key for key in self.broker._pending if key != first)
        self.assertTrue(self.broker.cancel(first))
        self.assertTrue(first_ran.is_set() is False)
        self.assertEqual(self.broker.pending_request_id(), second)
        self.assertTrue(self.broker.cancel(second))
        self.assertTrue(second_cancelled.wait(1))

    def test_timeout_timer_automatically_cancels_visible_request(self):
        cancelled = threading.Event()
        ran = threading.Event()
        hidden = []
        broker = ResourcePermissionBroker(
            self.manager, timer_factory=ManualTimer
        )
        broker.bind(
            show=lambda *args: None,
            hide=lambda: hidden.append(True),
        )
        broker.request(
            "jarvis", "file", "read", self.temp.name + "/timer-expiry.txt",
            "Read timed resource", "Timer expiry must deny.",
            run=ran.set, on_cancel=cancelled.set,
        )
        request_id = broker.pending_request_id()
        timer = broker._timers[request_id]
        self.assertTrue(timer.started)
        timer.fire()
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(ran.is_set())
        self.assertEqual(broker.pending_request_id(), "")
        self.assertTrue(hidden)
        self.assertTrue(timer.cancelled)

    def test_expired_visible_request_is_denied(self):
        now = [10.0]
        broker = ResourcePermissionBroker(self.manager, clock=lambda: now[0])
        shown = []
        cancelled = threading.Event()
        ran = threading.Event()
        broker.bind(lambda *args: shown.append(args), lambda: None)
        broker.request("jarvis", "file", "read", self.temp.name + "/expired.txt",
                       "Read expired", "Expiry test.", run=ran.set,
                       on_cancel=cancelled.set)
        request_id = broker.pending_request_id()
        now[0] += 91
        self.assertTrue(broker.resolve(request_id, "once"))
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(ran.is_set())
        self.assertEqual(self.manager.list_grants(), [])

    def test_oversized_resource_identity_is_rejected_before_prompt(self):
        with self.assertRaisesRegex(ValueError, "too long"):
            self.broker.request(
                "jarvis", "link", "open", "https://example.com/" + ("x" * 2100),
                "Open oversized link", "Target must be reviewable.",
                run=lambda: "should not run",
            )
        self.assertEqual(self.shown, [])

    def test_ui_presentation_failure_is_reported_as_denial(self):
        broker = ResourcePermissionBroker(self.manager)
        cancelled = threading.Event()
        broker.bind(
            show=lambda *args: (_ for _ in ()).throw(RuntimeError("widget unavailable")),
            hide=lambda: None,
        )
        status = broker.request(
            "jarvis", "file", "read", self.temp.name + "/show-failure.txt",
            "Read target", "UI must render.", run=lambda: "no",
            on_cancel=cancelled.set,
        )
        self.assertEqual(status, "denied_ui_failure")
        self.assertTrue(cancelled.wait(1))
        self.assertEqual(broker.pending_request_id(), "")

    def test_missing_ui_denies_and_releases_caller(self):
        broker = ResourcePermissionBroker(self.manager)
        cancelled = threading.Event()
        ran = threading.Event()
        status = broker.request(
            "jarvis", "file", "read", self.temp.name + "/no-ui.txt",
            "Read without UI", "Must fail closed.", run=ran.set,
            on_cancel=cancelled.set,
        )
        self.assertEqual(status, "denied_no_ui")
        self.assertTrue(cancelled.is_set())
        self.assertFalse(ran.is_set())

    def test_existing_exact_persistent_grant_bypasses_prompt(self):
        target = self.temp.name + "/allowed.txt"
        self.manager.approve_always("jarvis", "file", "read", target)
        completed = threading.Event()
        status = self.broker.request(
            "jarvis", "file", "read", target, "Read allowed file",
            "Exact resource.", run=completed.set,
        )
        self.assertEqual(status, "allowed_by_grant")
        self.assertTrue(completed.wait(2))
        self.assertEqual(self.shown, [])

    def test_corrupt_persistent_store_denies_always_and_releases_caller(self):
        self.manager._store_path.write_text("{broken", encoding="utf-8")
        cancelled = threading.Event()
        ran = threading.Event()
        self.broker.request(
            "jarvis", "file", "read", self.temp.name + "/corrupt.txt",
            "Read corrupt-store target", "Persistent store is corrupt.",
            run=ran.set, on_cancel=cancelled.set,
        )
        request_id = self.broker.pending_request_id()
        self.assertTrue(self.broker.resolve(request_id, "always"))
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(ran.is_set())
        self.assertEqual(self.manager._store_path.read_text(encoding="utf-8"), "{broken")

    def test_unknown_or_stale_request_id_cannot_grant_access(self):
        target = self.temp.name + "/stale.txt"
        self.broker.request("jarvis", "file", "read", target, "Read stale",
                            "Stale ID test.", run=lambda: "ok")
        active = self.broker.pending_request_id()
        self.assertFalse(self.broker.resolve("not-the-request", "once"))
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", target))
        self.assertEqual(self.broker.pending_request_id(), active)


if __name__ == "__main__":
    unittest.main()
