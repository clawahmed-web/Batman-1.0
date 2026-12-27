"""P208.94: cross-process locking for persistent resource grants."""
import json
import multiprocessing
import tempfile
import traceback
import unittest
from pathlib import Path
from unittest.mock import patch

from core.assistant_profiles import defaults
from core.resource_capabilities import ResourceCapabilityManager


def _grant_from_process(store, audit, process_index, barrier, results):
    try:
        with patch("core.assistant_profiles.initialize_profiles", return_value=defaults()):
            manager = ResourceCapabilityManager(Path(store), Path(audit))
            barrier.wait(timeout=20)
            for index in range(5):
                target = str(Path(store).parent / f"process-{process_index}-{index}.txt")
                manager.approve_always("jarvis", "file", "read", target)
        results.put(None)
    except BaseException as exc:
        results.put(traceback.format_exc())


class CrossProcessGrantStoreLockTests(unittest.TestCase):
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

    def test_independent_processes_do_not_lose_concurrent_grant_updates(self):
        ctx = multiprocessing.get_context("spawn")
        count = 4
        barrier = ctx.Barrier(count)
        results = ctx.Queue()
        workers = [
            ctx.Process(
                target=_grant_from_process,
                args=(str(self.store), str(self.audit), index, barrier, results),
            )
            for index in range(count)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(45)
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(5)
                self.fail("A grant writer process did not finish")
            self.assertEqual(worker.exitcode, 0)

        errors = [results.get(timeout=5) for _ in workers]
        # Assert one worker at a time so the whole child traceback is reported;
        # a list diff truncates it to a few hundred characters.
        for index, error in enumerate(errors):
            self.assertIsNone(error, f"grant writer {index} failed:\n{error}")
        manager = ResourceCapabilityManager(self.store, self.audit)
        self.assertEqual(len(manager.list_grants("jarvis")), count * 5)
        self.assertTrue((self.root / "grants.json.lock").is_file())

    def test_symlink_lock_file_is_rejected_without_touching_target(self):
        backing = self.root / "lock-backing"
        backing.write_bytes(b"lock")
        lock_path = self.root / "grants.json.lock"
        try:
            lock_path.symlink_to(backing)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable on this runner: {exc}")
        original = backing.read_bytes()
        manager = ResourceCapabilityManager(self.store, self.audit)
        with self.assertRaisesRegex(ValueError, "regular non-link"):
            manager.approve_always(
                "jarvis", "file", "read", str(self.root / "protected.txt")
            )
        self.assertEqual(backing.read_bytes(), original)
        self.assertTrue(lock_path.is_symlink())


if __name__ == "__main__":
    unittest.main()
