"""P208.93: grant-store path trust and independent-manager coordination."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager


class GrantStoreTrustBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = self.root / "grants.json"
        self.audit = self.root / "audit.jsonl"
        self.manager = ResourceCapabilityManager(self.store, self.audit)
        self.profiles_patch = patch(
            "core.assistant_profiles.initialize_profiles", return_value=defaults()
        )
        self.profiles_patch.start()
        self.addCleanup(self.profiles_patch.stop)

    def _target(self, name):
        return str(self.root / name)

    def test_directory_at_store_path_is_rejected_closed(self):
        self.store.mkdir()
        with self.assertRaisesRegex(ValueError, "regular non-link"):
            self.manager.list_grants()
        with self.assertRaisesRegex(ValueError, "regular non-link"):
            self.manager.approve_always("jarvis", "file", "read", self._target("report.txt"))

    def test_symlink_store_is_rejected_without_reading_or_overwriting_target(self):
        backing = self.root / "backing.json"
        backing.write_text(json.dumps({"version": 1, "grants": []}), encoding="utf-8")
        try:
            self.store.symlink_to(backing)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable on this runner: {exc}")

        original = backing.read_bytes()
        with self.assertRaisesRegex(ValueError, "regular non-link"):
            self.manager.list_grants()
        with self.assertRaisesRegex(ValueError, "regular non-link"):
            self.manager.approve_always("jarvis", "file", "read", self._target("report.txt"))
        self.assertEqual(backing.read_bytes(), original)
        self.assertTrue(self.store.is_symlink())

    def test_independent_manager_instances_share_process_local_store_lock(self):
        managers = [ResourceCapabilityManager(self.store, self.audit) for _ in range(6)]
        targets = [self._target(f"instance-{index}.txt") for index in range(30)]

        def add(item):
            manager_index, target = item
            managers[manager_index].approve_always("jarvis", "file", "read", target)

        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(add, [(index % len(managers), target)
                                for index, target in enumerate(targets)]))

        grants = self.manager.list_grants("jarvis")
        self.assertEqual(len(grants), len(targets))
        self.assertEqual(
            {row["resource_id"] for row in grants},
            {str(Path(target).resolve(strict=False)) for target in targets},
        )

    def test_replacing_regular_store_does_not_leave_staging_files(self):
        self.manager.approve_always("jarvis", "file", "read", self._target("one.txt"))
        self.manager.approve_always("jarvis", "file", "read", self._target("two.txt"))
        payload = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["grants"]), 2)
        self.assertEqual(list(self.root.glob(".grants.json.*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
