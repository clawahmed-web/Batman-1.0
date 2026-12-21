"""Shutdown side effects cannot strand the TaskGroup shutdown watcher."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import (
    ShutdownCoordinator,
    ShutdownSignal,
    complete_shutdown_sequence,
)


class ShutdownSignalGuaranteeTests(unittest.IsolatedAsyncioTestCase):
    async def _watch(self, coordinator):
        with self.assertRaises(ShutdownSignal):
            await coordinator.wait()

    async def test_success_signals_only_after_goodbye_and_summary_finish(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        events = []
        watcher = asyncio.create_task(self._watch(coordinator))

        async def goodbye():
            await asyncio.sleep(0)
            events.append("goodbye")

        async def summary():
            await asyncio.sleep(0)
            events.append("summary")

        await complete_shutdown_sequence(coordinator, goodbye, summary)
        await watcher
        self.assertCountEqual(events, ["goodbye", "summary"])

    async def test_goodbye_failure_does_not_prevent_summary_or_signal(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        errors = []
        summary_done = asyncio.Event()
        watcher = asyncio.create_task(self._watch(coordinator))

        async def goodbye():
            raise RuntimeError("voice provider failed")

        async def summary():
            summary_done.set()

        await complete_shutdown_sequence(coordinator, goodbye, summary, errors.append)
        await watcher
        self.assertTrue(summary_done.is_set())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], RuntimeError)

    async def test_summary_failure_does_not_prevent_goodbye_or_signal(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        errors = []
        goodbye_done = asyncio.Event()
        watcher = asyncio.create_task(self._watch(coordinator))

        async def goodbye():
            goodbye_done.set()

        async def summary():
            raise OSError("summary storage unavailable")

        await complete_shutdown_sequence(coordinator, goodbye, summary, errors.append)
        await watcher
        self.assertTrue(goodbye_done.is_set())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], OSError)

    async def test_self_cancelled_side_effect_is_reported_and_still_signals(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        errors = []
        watcher = asyncio.create_task(self._watch(coordinator))

        async def goodbye():
            raise asyncio.CancelledError("goodbye cancelled")

        async def summary():
            await asyncio.sleep(0)

        await complete_shutdown_sequence(coordinator, goodbye, summary, errors.append)
        await watcher
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], asyncio.CancelledError)

    async def test_cancelling_sequence_still_signals_then_propagates(self):
        coordinator = ShutdownCoordinator()
        coordinator.bind()
        started = asyncio.Event()
        watcher = asyncio.create_task(self._watch(coordinator))

        async def blocked():
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                pass

        task = asyncio.create_task(
            complete_shutdown_sequence(coordinator, blocked, blocked)
        )
        await started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        await asyncio.wait_for(watcher, timeout=1.0)

    async def test_production_tool_uses_guaranteed_signal_helper(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index('            elif name == "shutdown_jarvis":')
        end = source.index("            elif self._action_registry.has(name):", start)
        block = source[start:end]
        self.assertIn("await complete_shutdown_sequence(", block)
        self.assertIn("self._shutdown_requested = True", block)
        self.assertNotIn("self._shutdown_coordinator.signal()", block)


if __name__ == "__main__":
    unittest.main()
