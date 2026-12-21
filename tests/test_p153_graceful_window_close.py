"""Closing the desktop window must request orderly asyncio shutdown."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import (
    ShutdownCoordinator,
    ShutdownSignal,
    run_runtime,
    wait_or_shutdown,
)


class GracefulWindowCloseTests(unittest.TestCase):
    def test_idle_supervisor_wait_times_out_without_stopping_runtime(self):
        coordinator = ShutdownCoordinator()

        async def scenario():
            coordinator.bind()
            return await wait_or_shutdown(coordinator, 0.001)

        self.assertFalse(asyncio.run(scenario()))

    def test_idle_supervisor_wait_propagates_a_close_request(self):
        coordinator = ShutdownCoordinator()
        events = []

        async def runtime():
            coordinator.bind()
            asyncio.get_running_loop().call_soon(coordinator.signal)
            await wait_or_shutdown(coordinator, 1.0)

        run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, ["ui_quit"])

    def test_close_request_during_active_taskgroup_unwinds_before_ui_quit(self):
        coordinator = ShutdownCoordinator()
        events = []

        async def worker():
            try:
                await asyncio.Event().wait()
            finally:
                events.append("worker_stopped")

        async def runtime():
            coordinator.bind()
            async with asyncio.TaskGroup() as group:
                group.create_task(coordinator.wait())
                group.create_task(worker())
                asyncio.get_running_loop().call_soon(coordinator.signal)

        run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, ["worker_stopped", "ui_quit"])

    def test_window_close_is_intercepted_until_runtime_allows_it(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        start = source.index("    def closeEvent(self, event):")
        end = source.index("    def _request_runtime_close(self):", start)
        close_event = source[start:end]
        self.assertIn("if not self._runtime_close_allowed:", close_event)
        self.assertIn("event.ignore()", close_event)
        self.assertIn("self._close_requested_sig.emit()", close_event)
        self.assertIn("super().closeEvent(event)", close_event)

    def test_qt_close_handler_routes_to_threadsafe_runtime_request(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        ui = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        self.assertIn("ui.set_runtime_close_handler(request_runtime_close)", main)
        self.assertIn("jarvis.request_shutdown()", main)
        self.assertIn("ui.allow_runtime_close()", main)
        self.assertIn("loop.call_soon_threadsafe(self._start_shutdown)", main)
        self.assertIn("wait_or_shutdown(self._shutdown_coordinator, delay)", main)
        self.assertIn("ui.wait_for_api_key(close_requested)", main)
        self.assertIn("def set_runtime_close_handler(self, callback)", ui)
        self.assertIn("def wait_for_api_key(self, stop_event=None)", ui)

    def test_voice_shutdown_and_window_close_share_one_sequence(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('elif name == "shutdown_jarvis":', main)
        self.assertIn("if not self._start_shutdown():", main)
        self.assertIn("def _complete_shutdown(self)", main)
        shutdown = (ROOT / "app" / "core" / "runtime_shutdown.py").read_text(encoding="utf-8")
        self.assertIn("await complete_shutdown_sequence(", main)
        self.assertIn("finally:", shutdown)
        self.assertIn("coordinator.signal()", shutdown)


if __name__ == "__main__":
    unittest.main()
