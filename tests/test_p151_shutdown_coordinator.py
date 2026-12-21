"""Exercise the real shutdown coordinator rather than source-text contracts."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import (
    ShutdownCoordinator,
    ShutdownSignal,
    is_shutdown_signal,
)


class ShutdownCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_begin_claims_exactly_one_shutdown_sequence(self):
        coordinator = ShutdownCoordinator()
        self.assertTrue(coordinator.begin())
        self.assertFalse(coordinator.begin())
        self.assertFalse(coordinator.begin())

    async def test_waiter_unwinds_only_after_signal(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        waiter = asyncio.create_task(coordinator.wait())
        await asyncio.sleep(0)
        self.assertFalse(waiter.done())
        self.assertTrue(coordinator.signal())
        with self.assertRaises(ShutdownSignal):
            await waiter

    async def test_signal_before_wait_is_not_lost(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        self.assertTrue(coordinator.signal())
        with self.assertRaises(ShutdownSignal):
            await coordinator.wait()

    async def test_multiple_waiters_all_receive_shutdown_signal(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        waiters = [asyncio.create_task(coordinator.wait()) for _ in range(3)]
        await asyncio.sleep(0)
        self.assertTrue(coordinator.signal())
        results = await asyncio.gather(*waiters, return_exceptions=True)
        self.assertTrue(all(isinstance(item, ShutdownSignal) for item in results))

    async def test_unbound_coordinator_fails_closed(self):
        coordinator = ShutdownCoordinator()
        self.assertFalse(coordinator.signal())
        with self.assertRaisesRegex(RuntimeError, "not bound"):
            await coordinator.wait()

    async def test_nested_exception_groups_are_recognized_without_hiding_failures(self):
        signal = ShutdownSignal()
        shutdown_only = BaseExceptionGroup(
            "outer",
            [
                ExceptionGroup("inner", [signal, ShutdownSignal()]),
                BaseExceptionGroup("nested", [ShutdownSignal()]),
            ],
        )
        mixed = BaseExceptionGroup(
            "mixed",
            [shutdown_only, RuntimeError("real sibling failure")],
        )
        self.assertTrue(is_shutdown_signal(signal))
        self.assertTrue(is_shutdown_signal(shutdown_only))
        self.assertFalse(is_shutdown_signal(mixed))
        self.assertFalse(is_shutdown_signal(ValueError("not shutdown")))

    async def test_production_runtime_uses_the_coordinator_at_each_boundary(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("self._shutdown_coordinator = ShutdownCoordinator()", source)
        self.assertIn("self._shutdown_coordinator.bind()", source)
        self.assertIn("await self._shutdown_coordinator.wait()", source)
        helper = (ROOT / "app" / "core" / "runtime_shutdown.py").read_text(encoding="utf-8")
        self.assertIn("coordinator.signal()", helper)
        self.assertIn("finally:", helper)
        self.assertIn("if not self._shutdown_coordinator.begin():", source)
        self.assertIn("if is_shutdown_signal(e):", source)
        self.assertIn("is_shutdown_signal(e)", source)
        self.assertIn("run_runtime(jarvis.run, _on_runtime_shutdown)", source)
        self.assertNotIn("_shutdown_event", source)
        self.assertNotIn("_shutdown_started", source)


if __name__ == "__main__":
    unittest.main()
