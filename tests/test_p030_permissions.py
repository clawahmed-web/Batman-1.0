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
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, '_SOURCE_ROOT', self.root / 'Batman').start()
        patch.object(paths, 'is_compiled', return_value=False).start()
        patch.dict('os.environ', {'LOCALAPPDATA': str(self.root)}).start()
        initialize_profiles()
        permissions._pending.clear()
        self.shown = []
        self.hidden = threading.Event()
        permissions.bind(
            show=lambda *args: self.shown.append(args),
            hide=lambda: self.hidden.set(),
            log=lambda _message: None,
        )

    def tearDown(self):
        permissions._pending.clear()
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

    def test_always_allow_is_scoped_to_recipient_and_permission_category(self):
        status, ran, _ = self._request(scope='memory', recipient='edith')
        request_id = self.shown[-1][0]
        self.assertEqual(status, 'approval_pending')
        self.assertTrue(permissions.resolve_request(request_id, 'always'))
        self.assertTrue(ran.wait(2))
        self.assertTrue(permissions.has_grant('jarvis', 'edith', 'memory'))
        self.assertFalse(permissions.has_grant('jarvis', 'edith', 'tasks'))
        self.assertFalse(permissions.has_grant('friday', 'edith', 'memory'))
        self.assertFalse(permissions.has_grant('edith', 'edith', 'memory'))
        status2, ran2, _ = self._request(scope='memory', recipient='edith')
        self.assertEqual(status2, 'allowed_by_grant')
        self.assertTrue(ran2.wait(2))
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

    def test_second_pending_request_is_rejected_and_not_mixed(self):
        self.assertEqual(self._request()[0], 'approval_pending')
        cancelled = threading.Event()
        status, ran, _ = self._request(scope='tasks', on_cancel=cancelled.set)
        self.assertEqual(status, 'denied_pending_request')
        self.assertTrue(cancelled.is_set())
        self.assertFalse(ran.is_set())
        self.assertEqual(len(self.shown), 1)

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
