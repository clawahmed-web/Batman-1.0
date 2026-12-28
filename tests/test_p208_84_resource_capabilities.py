"""P208.84: separate OS-resource capabilities from assistant data-sharing consent."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager


class ResourceCapabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = root / "resource-capabilities.json"
        self.audit = root / "resource-audit.jsonl"
        self.manager = ResourceCapabilityManager(self.store, self.audit)
        self.profiles = defaults()
        self.profile_patch = patch(
            "core.assistant_profiles.initialize_profiles",
            return_value=self.profiles,
        )
        self.profile_patch.start()
        self.addCleanup(self.profile_patch.stop)

    def test_default_deny_and_profile_isolation(self):
        target = self.store.parent / "notes.txt"
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", str(target)))
        self.manager.approve_once("jarvis", "file", "read", str(target))
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", str(target)))
        self.assertFalse(self.manager.authorize("edith", "file", "read", str(target)))

    def test_one_time_approval_is_consumed_exactly_once(self):
        target = self.store.parent / "notes.txt"
        self.manager.approve_once("jarvis", "file", "read", str(target))
        results = []
        workers = [
            threading.Thread(target=lambda: results.append(
                self.manager.authorize("jarvis", "file", "read", str(target))
            ))
            for _ in range(8)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(2)
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 7)

    def test_one_time_approval_expires(self):
        now = [100.0]
        manager = ResourceCapabilityManager(
            self.store, self.audit, clock=lambda: now[0]
        )
        target = self.store.parent / "expires.txt"
        manager.approve_once("jarvis", "file", "read", str(target))
        now[0] += 91.0
        self.assertFalse(manager.authorize("jarvis", "file", "read", str(target)))

    def test_persistent_grant_is_exact_resource_and_read_only(self):
        first = self.store.parent / "one.txt"
        second = self.store.parent / "two.txt"
        self.manager.approve_always("jarvis", "file", "read", str(first))
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", str(first)))
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", str(second)))
        with self.assertRaisesRegex(ValueError, "one-time"):
            self.manager.approve_always("jarvis", "file", "write", str(first))
        self.assertFalse(self.manager.authorize("jarvis", "file", "write", str(first)))

    def test_folder_persistent_access_is_exact_not_recursive(self):
        folder = self.store.parent / "project"
        child = folder / "subfolder"
        self.manager.approve_always("edith", "folder", "list", str(folder))
        self.assertTrue(self.manager.authorize("edith", "folder", "list", str(folder)))
        self.assertFalse(self.manager.authorize("edith", "folder", "list", str(child)))

    def test_mutation_link_and_phone_launch_are_one_time_only(self):
        target = self.store.parent / "notes.txt"
        self.manager.approve_once("jarvis", "file", "delete", str(target))
        self.assertTrue(self.manager.authorize("jarvis", "file", "delete", str(target)))
        self.manager.approve_once("jarvis", "link", "open", "HTTPS://Example.com:443/path#fragment")
        self.assertTrue(self.manager.authorize("jarvis", "link", "open", "https://example.com/path#fragment"))
        self.assertFalse(self.manager.authorize("jarvis", "link", "open", "https://example.com/path"))
        self.manager.approve_once("jarvis", "phone_app", "launch", "com.example.app")
        self.assertTrue(self.manager.authorize("jarvis", "phone_app", "launch", "com.example.app"))
        self.assertEqual(self.manager.list_grants(), [])

    def test_invalid_link_scheme_credentials_and_phone_identifiers_are_rejected(self):
        for url in ("file:///etc/passwd", "javascript:alert(1)",
                    "https://user:pass@example.com/"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.manager.approve_once("jarvis", "link", "open", url)
        for app_id in ("", "com example.app", "../app", "app name"):
            with self.subTest(app_id=app_id):
                with self.assertRaises(ValueError):
                    self.manager.approve_once("jarvis", "phone_app", "launch", app_id)

    def test_unsupported_operation_and_unknown_profile_fail_closed(self):
        with self.assertRaises(ValueError):
            self.manager.approve_once("jarvis", "file", "launch", "anything")
        with self.assertRaises(ValueError):
            self.manager.approve_once("unknown", "file", "read", "/tmp/x")
        self.assertFalse(self.manager.authorize("unknown", "file", "read", "/tmp/x"))

    def test_revoke_removes_exact_persistent_and_pending_grant(self):
        target = self.store.parent / "notes.txt"
        other = self.store.parent / "other.txt"
        write_target = self.store.parent / "write-only.txt"
        self.manager.approve_always("jarvis", "file", "read", str(target))
        self.manager.approve_always("jarvis", "file", "read", str(other))
        self.manager.approve_once("jarvis", "file", "write", str(write_target))
        self.assertTrue(self.manager.revoke("jarvis", "file", "read", str(target)))
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", str(target)))
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", str(other)))
        # A one-time approval is independently revocable before execution.
        self.assertTrue(self.manager.revoke("jarvis", "file", "write", str(write_target)))
        self.assertFalse(self.manager.authorize("jarvis", "file", "write", str(write_target)))

    def test_corrupt_persistent_store_denies_without_overwriting_original(self):
        original = b"{broken"
        self.store.write_bytes(original)
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", "/tmp/secret.txt"))
        with self.assertRaises(ValueError):
            self.manager.approve_always("jarvis", "file", "read", "/tmp/secret.txt")
        self.assertEqual(self.store.read_bytes(), original)

    def test_invalid_stale_profile_row_fails_closed_without_store_rewrite(self):
        original = json.dumps({
            "version": 1,
            "grants": [{
                "profile": "removed-assistant",
                "resource_type": "file",
                "operation": "read",
                "resource_id": str(self.store.parent / "old-secret.txt"),
                "created": "2026-12-23T00:00:00+00:00",
            }],
        }).encode("utf-8")
        self.store.write_bytes(original)
        self.assertFalse(self.manager.authorize(
            "jarvis", "file", "read", str(self.store.parent / "old-secret.txt")
        ))
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.manager.approve_always(
                "jarvis", "file", "read", str(self.store.parent / "new.txt")
            )
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.manager.revoke(
                "jarvis", "file", "read", str(self.store.parent / "old-secret.txt")
            )
        self.assertEqual(self.store.read_bytes(), original)

    def test_noncanonical_persistent_identity_is_not_silently_normalized(self):
        target = self.store.parent / "notes.txt"
        original = json.dumps({
            "version": 1,
            "grants": [{
                "profile": "jarvis",
                "resource_type": "file",
                "operation": "read",
                # Build the alias as raw text: pathlib collapses /./ while
                # constructing a Path, which made this regression ineffective
                # on POSIX runners even though it remained visible on Windows.
                "resource_id": f"{target.parent.as_posix()}/./{target.name}",
                "created": "2026-12-23T00:00:00+00:00",
            }],
        }).encode("utf-8")
        self.store.write_bytes(original)
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", str(target)))
        with self.assertRaisesRegex(ValueError, "invalid"):
            self.manager.approve_always("jarvis", "file", "read", str(target))
        self.assertEqual(self.store.read_bytes(), original)

    def test_stale_profile_grant_blocks_listing_and_revocation_without_rewrite(self):
        payload = {
            "version": 1,
            "grants": [{
                "profile": "deleted-profile",
                "resource_type": "file",
                "operation": "read",
                "resource_id": str(self.store.parent / "old.txt"),
                "created": "2026-12-23T00:00:00+00:00",
            }],
        }
        original = json.dumps(payload).encode("utf-8")
        self.store.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "stale grant"):
            self.manager.list_grants()
        with self.assertRaisesRegex(ValueError, "stale grant"):
            self.manager.revoke(
                "jarvis", "file", "read", str(self.store.parent / "old.txt")
            )
        self.assertEqual(self.store.read_bytes(), original)

    def test_audit_records_decisions_without_resource_paths_or_urls(self):
        secret = str(self.store.parent / "private-name.txt")
        self.manager.approve_once("jarvis", "file", "read", secret)
        self.manager.authorize("jarvis", "file", "read", secret)
        rows = [json.loads(line) for line in self.audit.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["event"] == "approved_once" for row in rows))
        self.assertTrue(all("resource_id" not in row for row in rows))
        self.assertNotIn(secret, self.audit.read_text(encoding="utf-8"))

    def test_persistent_store_is_versioned_and_atomically_replaced(self):
        target = self.store.parent / "notes.txt"
        self.manager.approve_always("jarvis", "file", "read", str(target))
        payload = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)
        self.assertEqual(len(payload["grants"]), 1)
        self.assertFalse(self.store.with_name(self.store.name + ".tmp").exists())


if __name__ == "__main__":
    unittest.main()
