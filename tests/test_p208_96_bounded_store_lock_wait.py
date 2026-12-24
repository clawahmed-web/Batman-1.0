"""P208.96: bounded cross-process grant-store lock acquisition."""
import multiprocessing
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager
def _hold_store_lock_until_terminated(store, audit, ready):
    manager = ResourceCapabilityManager(Path(store), Path(audit))
    with manager._store_transaction():
        ready.set()
        while True:
            time.sleep(0.1)




class BoundedStoreLockTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = self.root / "grants.json"
        self.audit = self.root / "audit.jsonl"
        self.profiles_patch = patch(
            "core.assistant_profiles.initialize_profiles", return_value=defaults()
        )
        self.profiles_patch.start()
        self.addCleanup(self.profiles_patch.stop)

    def _start_holder(self):
        ctx = multiprocessing.get_context("spawn")
        ready = ctx.Event()
        worker = ctx.Process(
            target=_hold_store_lock_until_terminated,
            args=(str(self.store), str(self.audit), ready),
        )
        worker.start()
        self.assertTrue(ready.wait(25), "child did not acquire the store lock")
        self.addCleanup(self._stop_worker, worker)
        return worker

    @staticmethod
    def _stop_worker(worker):
        if worker.is_alive():
            worker.terminate()
            worker.join(10)
        if worker.is_alive():
            raise AssertionError("lock-owning worker did not terminate")

    def test_persistent_grant_fails_closed_after_bounded_lock_wait(self):
        worker = self._start_holder()
        manager = ResourceCapabilityManager(
            self.store, self.audit, lock_timeout_seconds=0.25
        )
        started = time.monotonic()
        with self.assertRaisesRegex(ValueError, "timed out after 0.25 seconds"):
            manager.approve_always(
                "jarvis", "file", "read", str(self.root / "blocked.txt")
            )
        elapsed = time.monotonic() - started
        self.assertGreaterEqual(elapsed, 0.20)
        self.assertLess(elapsed, 2.0)
        self.assertFalse(self.store.exists())
        self._stop_worker(worker)
        manager.approve_always(
            "jarvis", "file", "read", str(self.root / "after-release.txt")
        )
        self.assertEqual(len(manager.list_grants("jarvis")), 1)

    def test_one_time_approval_does_not_wait_for_persistent_store_lock(self):
        manager = ResourceCapabilityManager(
            self.store, self.audit, lock_timeout_seconds=0.15
        )
        resource = str(self.root / "one-shot.txt")
        manager.approve_once("jarvis", "file", "read", resource)
        worker = self._start_holder()
        started = time.monotonic()
        self.assertTrue(manager.authorize("jarvis", "file", "read", resource))
        self.assertLess(time.monotonic() - started, 0.10)
        # The one-time decision is consumed; a persistent lookup still observes
        # the held OS lock and fails closed at the configured deadline.
        with self.assertRaisesRegex(ValueError, "timed out"):
            manager.authorize(
                "jarvis", "file", "read", str(self.root / "persistent.txt")
            )
        self._stop_worker(worker)

    def test_invalid_lock_timeout_values_are_rejected(self):
        for invalid in (-1, float("inf"), float("nan"), True, "1", 10**1000, 301):
            with self.subTest(timeout=invalid):
                with self.assertRaises(ValueError):
                    ResourceCapabilityManager(
                        self.store, self.audit, lock_timeout_seconds=invalid
                    )

    def test_zero_timeout_still_attempts_immediate_lock_once(self):
        manager = ResourceCapabilityManager(
            self.store, self.audit, lock_timeout_seconds=0
        )
        manager.approve_always(
            "jarvis", "file", "read", str(self.root / "immediate.txt")
        )
        self.assertEqual(len(manager.list_grants("jarvis")), 1)


if __name__ == "__main__":
    unittest.main()
