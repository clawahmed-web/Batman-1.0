"""P208.92: durable atomic persistence tests for OS-resource grants."""
import json
import os
import stat
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager


class AtomicResourceGrantStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = self.root / "resource-capabilities.json"
        self.audit = self.root / "resource-audit.jsonl"
        self.manager = ResourceCapabilityManager(self.store, self.audit)
        self.profiles_patch = patch(
            "core.assistant_profiles.initialize_profiles", return_value=defaults()
        )
        self.profiles_patch.start()
        self.addCleanup(self.profiles_patch.stop)

    def _grant(self, name):
        return str(self.root / name)

    def test_store_write_uses_unique_private_temp_and_flushes_before_replace(self):
        target = self._grant("private-report.txt")
        with patch("core.resource_capabilities.os.fsync", wraps=os.fsync) as fsync:
            self.manager.approve_always("jarvis", "file", "read", target)
        self.assertTrue(self.store.exists())
        payload = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)
        self.assertEqual(len(payload["grants"]), 1)
        self.assertGreaterEqual(fsync.call_count, 1)
        self.assertEqual(list(self.root.glob(".resource-capabilities.json.*.tmp")), [])
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(self.store.stat().st_mode), 0o600)

    def test_atomic_replace_failure_preserves_previous_store_and_cleans_temp(self):
        original_target = self._grant("original.txt")
        new_target = self._grant("new.txt")
        self.manager.approve_always("jarvis", "file", "read", original_target)
        original_bytes = self.store.read_bytes()

        with patch(
            "core.resource_capabilities.os.replace",
            side_effect=OSError("simulated atomic rename failure"),
        ):
            with self.assertRaisesRegex(OSError, "rename failure"):
                self.manager.approve_always("jarvis", "file", "read", new_target)

        self.assertEqual(self.store.read_bytes(), original_bytes)
        self.assertEqual(list(self.root.glob(".resource-capabilities.json.*.tmp")), [])
        self.assertTrue(self.manager.authorize("jarvis", "file", "read", original_target))
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", new_target))

    def test_file_fsync_failure_does_not_replace_existing_store(self):
        original_target = self._grant("stable.txt")
        new_target = self._grant("not-committed.txt")
        self.manager.approve_always("jarvis", "file", "read", original_target)
        original_bytes = self.store.read_bytes()

        with patch(
            "core.resource_capabilities.os.fsync",
            side_effect=OSError("simulated flush failure"),
        ):
            with self.assertRaisesRegex(OSError, "flush failure"):
                self.manager.approve_always("jarvis", "file", "read", new_target)

        self.assertEqual(self.store.read_bytes(), original_bytes)
        self.assertEqual(list(self.root.glob(".resource-capabilities.json.*.tmp")), [])
        self.assertFalse(self.manager.authorize("jarvis", "file", "read", new_target))

    def test_concurrent_same_manager_grants_and_revocations_preserve_consistent_store(self):
        targets = [self._grant(f"parallel-{index}.txt") for index in range(24)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(
                lambda target: self.manager.approve_always("jarvis", "file", "read", target),
                targets,
            ))

        grants = self.manager.list_grants("jarvis")
        self.assertEqual(len(grants), len(targets))
        # Windows may expose the same temporary directory through its 8.3 alias
        # before canonicalization; compare the exact canonical identities stored
        # by the manager, not the caller's uncanonicalized input spellings.
        expected_identities = {
            str(Path(target).resolve(strict=False)) for target in targets
        }
        self.assertEqual({row["resource_id"] for row in grants}, expected_identities)

        with ThreadPoolExecutor(max_workers=8) as pool:
            revoked = list(pool.map(
                lambda target: self.manager.revoke("jarvis", "file", "read", target),
                targets,
            ))
        self.assertTrue(all(revoked))
        self.assertEqual(self.manager.list_grants("jarvis"), [])
        self.assertEqual(list(self.root.glob(".resource-capabilities.json.*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
