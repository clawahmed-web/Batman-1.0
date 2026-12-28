import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from core import paths
from core.assistant_profiles import initialize_profiles
from core import permissions


class AssistantPermissionTests(unittest.TestCase):
    def setUp(self):
        # A Windows handle can outlive the test by a moment, and the cleanup then
        # fails with "directory is not empty" on a folder that is only this test's
        # scratch space. The folder is disposable, so the cleanup is allowed to
        # leave it behind rather than fail a build for it.
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, '_SOURCE_ROOT', self.root / 'Batman').start()
        patch.object(paths, 'is_compiled', return_value=False).start()
        patch.dict('os.environ', {'LOCALAPPDATA': str(self.root)}).start()
        initialize_profiles()
        permissions._pending.clear()
        permissions._active_request_id = ""
        permissions._displayed_request_id = ""
        permissions._transitioning = False
        self.shown = []
        self.hidden = threading.Event()
        permissions.bind(
            show=lambda *args: self.shown.append(args),
            hide=lambda: self.hidden.set(),
            log=lambda _message: None,
        )

    def tearDown(self):
        permissions._pending.clear()
        permissions._active_request_id = ""
        permissions._displayed_request_id = ""
        permissions._transitioning = False
        permissions.bind(None, None, None)

    def _request(self, scope='memory', recipient='edith', sender='jarvis', on_cancel=None):
        ran = threading.Event()
        results = []
        status = permissions.request_share(
            sender, recipient, scope,
            f"Share {scope} with {recipient}",
            "Only the selected scope is shared; no unrelated data is included.",
            run=lambda: (ran.set() or "shared"),
            report=results.append,
            on_cancel=on_cancel,
        )
        return status, ran, results

    def test_default_requires_explicit_one_time_approval_each_operation(self):
        status, ran, _ = self._request()
        self.assertEqual(status, 'approval_pending')
        request_id, title, detail, allow_always = self.shown[-1]
        self.assertIn("JARVIS → EDITH", title)
        self.assertIn("Scope: memory", detail)
        self.assertTrue(allow_always)
        self.assertFalse(ran.is_set())
        self.assertTrue(permissions.resolve_request(request_id, 'once'))
        self.assertTrue(ran.wait(2))
        self.assertFalse(permissions.has_grant('jarvis', 'edith', 'memory'))
        status2, ran2, _ = self._request()
        self.assertEqual(status2, 'approval_pending')
        self.assertFalse(ran2.is_set())

    def _wait_for_share_report(self, ran, results):
        self.assertTrue(ran.wait(2))
        # The operation signals completion before its worker writes the audit
        # row. Wait for the report callback, which runs after that write, so
        # TemporaryDirectory cleanup cannot race a daemon thread on Windows.
        deadline = time.monotonic() + 2
        while not results and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(results, ["shared"])

    def test_always_allow_is_scoped_to_recipient_and_permission_category(self):
        status, ran, results = self._request(scope='memory', recipient='edith')
        request_id = self.shown[-1][0]
        self.assertEqual(status, 'approval_pending')
        self.assertTrue(permissions.resolve_request(request_id, 'always'))
        self.assertTrue(ran.wait(2))
        # The operation sets its event before the worker writes the audit row
        # and invokes the report callback. Wait for that callback so temporary
        # directory cleanup cannot race the worker's final file I/O.
        deadline = time.monotonic() + 2
        while not results and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(results, ["shared"])
        self.assertTrue(permissions.has_grant('jarvis', 'edith', 'memory'))
        self.assertFalse(permissions.has_grant('jarvis', 'edith', 'tasks'))
        self.assertFalse(permissions.has_grant('friday', 'edith', 'memory'))
        self.assertFalse(permissions.has_grant('edith', 'edith', 'memory'))
        status2, ran2, results2 = self._request(scope='memory', recipient='edith')
        self.assertEqual(status2, 'allowed_by_grant')
        self.assertTrue(ran2.wait(2))
        # A successful operation signals ran before its audit write and report
        # callback finish. Wait for the callback before TemporaryDirectory cleanup.
        deadline = time.monotonic() + 2
        while not results2 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(results2, ["shared"])
        self.assertEqual(len(self.shown), 1)

    def test_revocation_removes_only_requested_scope_or_all_for_recipient(self):
        for scope in ('memory', 'tasks'):
            self._request(scope=scope)
            permissions.resolve_request(self.shown[-1][0], 'always')
        self.assertTrue(permissions.has_grant('jarvis', 'edith', 'memory'))
        self.assertTrue(permissions.has_grant('jarvis', 'edith', 'tasks'))
        self.assertEqual(permissions.revoke_grant('jarvis', 'edith', 'memory'), 1)
        self.assertFalse(permissions.has_grant('jarvis', 'edith', 'memory'))
        self.assertTrue(permissions.has_grant('jarvis', 'edith', 'tasks'))
        self.assertEqual(permissions.revoke_grant('jarvis', 'edith'), 1)
        self.assertEqual(permissions.list_grants(), [])

    def test_adult_fantasy_is_never_persistently_granted(self):
        status, ran, _ = self._request(scope='adult_fantasy')
        request_id, _title, _detail, allow_always = self.shown[-1]
        self.assertEqual(status, 'approval_pending')
        self.assertFalse(allow_always)
        self.assertTrue(permissions.resolve_request(request_id, 'always'))
        self.assertFalse(ran.wait(0.2))
        self.assertFalse(permissions.has_grant('jarvis', 'edith', 'adult_fantasy'))
        status2, ran2, results2 = self._request(scope='adult_fantasy')
        self.assertEqual(status2, 'approval_pending')
        self.assertTrue(permissions.resolve_request(self.shown[-1][0], 'once'))
        self.assertTrue(ran2.wait(2))
        # ran is set inside the operation, before the worker writes its audit
        # record and invokes report. Wait for report so TemporaryDirectory
        # cleanup cannot race the daemon's final file write.
        deadline = time.monotonic() + 2
        while not results2 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(results2, ["shared"])

    def test_denial_and_missing_ui_fail_closed(self):
        cancelled = threading.Event()
        status, ran, _ = self._request(on_cancel=cancelled.set)
        self.assertEqual(status, 'approval_pending')
        self.assertTrue(permissions.resolve_request(self.shown[-1][0], 'deny'))
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(ran.is_set())
        permissions.bind(None, None, None)
        cancelled2 = threading.Event()
        status2, ran2, _ = self._request(on_cancel=cancelled2.set)
        self.assertEqual(status2, 'denied_no_ui')
        self.assertTrue(cancelled2.is_set())
        self.assertFalse(ran2.is_set())

    def test_multiple_pending_requests_queue_and_require_independent_approval(self):
        first_status, first_ran, _ = self._request()
        first_id = self.shown[-1][0]
        second_cancelled = threading.Event()
        second_status, second_ran, _ = self._request(
            scope='tasks', on_cancel=second_cancelled.set
        )
        second_id = next(key for key in permissions._pending if key != first_id)
        third_cancelled = threading.Event()
        third_status, third_ran, _ = self._request(
            scope='files', on_cancel=third_cancelled.set
        )
        third_id = next(key for key in permissions._pending
                        if key not in {first_id, second_id})

        self.assertEqual(
            (first_status, second_status, third_status),
            ('approval_pending', 'approval_pending', 'approval_pending'),
        )
        self.assertEqual(len(self.shown), 1)
        self.assertEqual(permissions.pending_request_id(), first_id)
        # A queued request cannot be approved before its own banner is shown.
        self.assertFalse(permissions.resolve_request(second_id, 'once'))
        self.assertFalse(second_ran.is_set())

        self.assertTrue(permissions.resolve_request(first_id, 'once'))
        self.assertTrue(first_ran.wait(2))
        self.assertEqual(len(self.shown), 2)
        self.assertEqual(self.shown[-1][0], second_id)
        self.assertEqual(permissions.pending_request_id(), second_id)

        # The sender may revoke a queued request without hiding the active one.
        self.assertTrue(permissions.resolve_request(third_id, 'deny'))
        self.assertTrue(third_cancelled.wait(1))
        self.assertEqual(permissions.pending_request_id(), second_id)
        self.assertEqual(len(self.shown), 2)
        self.assertFalse(third_ran.is_set())

        self.assertTrue(permissions.resolve_request(second_id, 'once'))
        self.assertTrue(second_ran.wait(2))
        self.assertEqual(permissions.pending_request_id(), '')
        self.assertEqual(len(permissions._pending), 0)

    def test_request_is_not_displayed_until_runtime_tracking_is_ready(self):
        entered = threading.Event()
        release = threading.Event()
        result = {}

        def submit():
            result["status"] = permissions.request_share(
                'jarvis', 'edith', 'tasks',
                'Tracked request', 'Wait for the runtime ticket mapping',
                run=lambda: 'done',
                on_request=lambda _request_id: (entered.set(), release.wait(2)),
            )

        worker = threading.Thread(target=submit)
        worker.start()
        self.assertTrue(entered.wait(1))
        self.assertEqual(self.shown, [])
        self.assertEqual(permissions.pending_request_id(), '')
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result["status"], 'approval_pending')
        self.assertEqual(len(self.shown), 1)
        self.assertEqual(permissions.pending_request_id(), self.shown[0][0])

    def test_expired_queued_request_is_cancelled_before_it_is_shown(self):
        first_status, first_ran, _ = self._request()
        first_id = self.shown[-1][0]
        expired_cancelled = threading.Event()
        second_status, second_ran, _ = self._request(
            scope='tasks', on_cancel=expired_cancelled.set
        )
        second_id = next(key for key in permissions._pending if key != first_id)
        permissions._pending[second_id].created_at -= permissions.REQUEST_TIMEOUT_SECONDS + 1

        self.assertEqual((first_status, second_status),
                         ('approval_pending', 'approval_pending'))
        self.assertTrue(permissions.resolve_request(first_id, 'once'))
        self.assertTrue(first_ran.wait(2))
        self.assertTrue(expired_cancelled.wait(1))
        self.assertEqual(len(self.shown), 1)
        self.assertEqual(permissions.pending_request_id(), '')
        self.assertFalse(second_ran.is_set())
        self.assertEqual(len(permissions._pending), 0)

    def test_banner_hide_and_next_prompt_promotion_are_serialized(self):
        first_status, first_ran, first_results = self._request()
        first_id = self.shown[-1][0]
        second_status, _second_ran, _ = self._request(scope='tasks')
        second_id = next(key for key in permissions._pending if key != first_id)

        hide_entered = threading.Event()
        allow_hide = threading.Event()

        def slow_hide():
            hide_entered.set()
            allow_hide.wait(2)

        permissions.bind(
            show=lambda *args: self.shown.append(args),
            hide=slow_hide,
            log=lambda _message: None,
        )
        resolved = {}
        worker = threading.Thread(
            target=lambda: resolved.setdefault(
                "result", permissions.resolve_request(first_id, 'once')
            )
        )
        worker.start()
        self.assertTrue(hide_entered.wait(1))

        third_status, _third_ran, _ = self._request(scope='files')
        self.assertEqual(third_status, 'approval_pending')
        self.assertEqual(len(self.shown), 1)
        self.assertTrue(permissions._transitioning)

        allow_hide.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertTrue(resolved["result"])
        self.assertTrue(first_ran.wait(2))
        # Approval starts a daemon worker. Wait for its report callback too:
        # the worker writes the audit row after run() returns, so waiting only
        # for first_ran can let TemporaryDirectory cleanup race that final write.
        deadline = time.monotonic() + 2
        while not first_results and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(first_results, ["shared"])
        self.assertFalse(permissions._transitioning)
        self.assertEqual(self.shown[-1][0], second_id)
        self.assertEqual(permissions.pending_request_id(), second_id)
        self.assertEqual(len(self.shown), 2)

    def test_stale_visible_request_expires_when_queue_advances(self):
        first_cancelled = threading.Event()
        first_status, first_ran, _ = self._request(on_cancel=first_cancelled.set)
        first_id = self.shown[-1][0]
        second_status, second_ran, _ = self._request(scope='tasks')
        second_id = next(key for key in permissions._pending if key != first_id)
        permissions._pending[first_id].created_at -= permissions.REQUEST_TIMEOUT_SECONDS + 1

        third_status, third_ran, _ = self._request(scope='files')
        self.assertEqual(
            (first_status, second_status, third_status),
            ('approval_pending', 'approval_pending', 'approval_pending'),
        )
        self.assertTrue(first_cancelled.wait(1))
        self.assertEqual(self.shown[-1][0], second_id)
        self.assertEqual(permissions.pending_request_id(), second_id)
        self.assertEqual(len(self.shown), 2)
        self.assertFalse(first_ran.is_set())
        self.assertFalse(second_ran.is_set())
        self.assertFalse(third_ran.is_set())

    def test_queued_only_resolution_refuses_a_request_after_promotion(self):
        first_status, first_ran, _ = self._request()
        first_id = self.shown[-1][0]
        second_status, second_ran, _ = self._request(scope="tasks")
        second_id = next(key for key in permissions._pending if key != first_id)
        self.assertEqual((first_status, second_status),
                         ("approval_pending", "approval_pending"))
        self.assertTrue(permissions.resolve_request(second_id, "deny", queued_only=True))
        self.assertEqual(permissions.pending_request_id(), first_id)
        self.assertFalse(second_ran.is_set())
        third_status, third_ran, _ = self._request(scope="files")
        third_id = next(key for key in permissions._pending if key != first_id)
        self.assertEqual(third_status, "approval_pending")
        self.assertTrue(permissions.resolve_request(first_id, "once"))
        self.assertTrue(first_ran.wait(2))
        self.assertEqual(permissions.pending_request_id(), third_id)
        self.assertFalse(permissions.resolve_request(third_id, "deny", queued_only=True))
        self.assertEqual(permissions.pending_request_id(), third_id)
        self.assertFalse(third_ran.is_set())
        self.assertTrue(permissions.resolve_request(third_id, "deny"))

    def test_pending_consent_queue_has_a_hard_capacity(self):
        statuses = []
        cancelled = []
        for index in range(permissions.MAX_PENDING_REQUESTS):
            status = permissions.request_share(
                'jarvis', 'edith', 'tasks',
                f'Queued request {index}', 'Bounded test request',
                run=lambda: 'unused',
                on_cancel=lambda: cancelled.append(True),
            )
            statuses.append(status)
        self.assertTrue(all(status == 'approval_pending' for status in statuses))
        overflow = permissions.request_share(
            'jarvis', 'edith', 'tasks', 'Overflow request',
            'Must fail closed when the queue is full',
            run=lambda: 'unused',
            on_cancel=lambda: cancelled.append(True),
        )
        self.assertEqual(overflow, 'denied_queue_full')
        self.assertEqual(len(permissions._pending), permissions.MAX_PENDING_REQUESTS)
        self.assertEqual(len(self.shown), 1)
        self.assertEqual(len(cancelled), 1)

    def test_invalid_profile_or_scope_is_rejected(self):
        with self.assertRaises(ValueError):
            self._request(scope='device_access')
        with self.assertRaises(ValueError):
            permissions.request_share('jarvis', 'edith', ['memory'], 'x', 'y', lambda: 'x')
        with self.assertRaises(ValueError):
            permissions.request_share('../outside', 'edith', 'memory', 'x', 'y', lambda: 'x')

    def test_audit_never_contains_shared_payload(self):
        secret = 'DO_NOT_WRITE_THIS_SECRET_PAYLOAD'
        permissions.request_share('jarvis', 'edith', 'memory', 'Share note', secret,
                                   lambda: 'ok')
        audit = (paths.config_dir() / 'batman_permission_audit.jsonl').read_text(encoding='utf-8')
        self.assertNotIn(secret, audit)
        rows = [json.loads(line) for line in audit.splitlines()]
        self.assertTrue(any(row['event'] == 'requested' for row in rows))

    def test_corrupt_store_disables_grants_without_overwriting_original(self):
        path = paths.config_dir() / 'batman_permissions.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        original = b'{broken json'
        path.write_bytes(original)
        self.assertFalse(permissions.has_grant('jarvis', 'edith', 'memory'))
        with self.assertRaises(ValueError):
            permissions.revoke_grant('jarvis', 'edith')
        self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
