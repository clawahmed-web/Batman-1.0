"""P208.95: parent trust, lock lifecycle and fail-closed behavior."""
import multiprocessing
import os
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


class StoreLockLifecycleTests(unittest.TestCase):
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

    def test_parent_symlink_is_rejected(self):
        real = self.root / "real"
        real.mkdir()
        alias = self.root / "alias"
        try:
            alias.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"directory symlink unavailable: {exc}")
        manager = ResourceCapabilityManager(alias / "grants.json", self.audit)
        with self.assertRaisesRegex(ValueError, "real non-link directory"):
            manager.approve_always(
                "jarvis", "file", "read", str(self.root / "protected.txt")
            )
        self.assertFalse((real / "grants.json.lock").exists())

    @unittest.skipIf(os.name == "nt", "POSIX directory mode/owner contract")
    def test_group_or_world_writable_parent_is_rejected(self):
        os.chmod(self.root, 0o777)
        try:
            manager = ResourceCapabilityManager(self.store, self.audit)
            with self.assertRaisesRegex(ValueError, "not group/world writable"):
                manager.approve_always(
                    "jarvis", "file", "read", str(self.root / "protected.txt")
                )
            self.assertFalse(self.store.exists())
            self.assertFalse(self.root.joinpath("grants.json.lock").exists())
        finally:
            os.chmod(self.root, 0o700)

    @unittest.skipIf(os.name == "nt", "POSIX lock-file mode contract")
    def test_existing_lock_file_with_broad_permissions_is_rejected(self):
        lock_path = self.root / "grants.json.lock"
        lock_path.write_bytes(b"lock")
        os.chmod(lock_path, 0o644)
        manager = ResourceCapabilityManager(self.store, self.audit)
        with self.assertRaisesRegex(ValueError, "user-owned, private"):
            manager.approve_always(
                "jarvis", "file", "read", str(self.root / "protected.txt")
            )
        self.assertFalse(self.store.exists())

    @unittest.skipIf(os.name == "nt", "POSIX hard-link metadata contract")
    def test_hardlinked_lock_file_is_rejected(self):
        lock_path = self.root / "grants.json.lock"
        lock_path.write_bytes(b"lock")
        os.chmod(lock_path, 0o600)
        alias = self.root / "lock-alias"
        try:
            os.link(lock_path, alias)
        except OSError as exc:
            self.skipTest(f"hard links unavailable: {exc}")
        manager = ResourceCapabilityManager(self.store, self.audit)
        with self.assertRaisesRegex(ValueError, "one link"):
            manager.approve_always(
                "jarvis", "file", "read", str(self.root / "protected.txt")
            )
        self.assertFalse(self.store.exists())

    def test_lock_acquisition_error_fails_closed_for_grant_and_authorize(self):
        manager = ResourceCapabilityManager(self.store, self.audit)
        protected = str(self.root / "protected.txt")
        manager.approve_always("jarvis", "file", "read", protected)
        if os.name == "nt":
            import msvcrt
            lock_target = "msvcrt.locking"
        else:
            import fcntl
            lock_target = "fcntl.flock"
        with patch(lock_target, side_effect=OSError("simulated lock failure")):
            with self.assertRaisesRegex(ValueError, "lock acquisition failed"):
                manager.approve_always(
                    "jarvis", "file", "read", str(self.root / "another.txt")
                )
            with self.assertRaisesRegex(ValueError, "lock acquisition failed"):
                manager.authorize("jarvis", "file", "read", protected)
        self.assertEqual(len(manager.list_grants("jarvis")), 1)

    def test_os_releases_lock_after_owner_process_is_terminated(self):
        ctx = multiprocessing.get_context("spawn")
        ready = ctx.Event()
        worker = ctx.Process(
            target=_hold_store_lock_until_terminated,
            args=(str(self.store), str(self.audit), ready),
        )
        worker.start()
        try:
            self.assertTrue(ready.wait(25), "child did not acquire the store lock")
        finally:
            worker.terminate()
            worker.join(10)
        self.assertFalse(worker.is_alive())
        manager = ResourceCapabilityManager(self.store, self.audit)
        manager.approve_always(
            "jarvis", "file", "read", str(self.root / "after-crash.txt")
        )
        self.assertEqual(len(manager.list_grants("jarvis")), 1)


if __name__ == "__main__":
    unittest.main()
