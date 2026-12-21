"""The Qt quit callback must run only after asyncio-owned cleanup is done."""
import asyncio
import sys
import unittest
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import ShutdownCoordinator, ShutdownSignal, run_runtime


class RuntimeUnwindBoundaryTests(unittest.TestCase):
    def test_ui_callback_runs_after_taskgroup_and_session_context_cleanup(self):
        events = []
        coordinator = ShutdownCoordinator()

        @asynccontextmanager
        async def session_resource():
            events.append("session_enter")
            try:
                yield
            finally:
                events.append("session_exit")

        async def background_worker():
            try:
                await asyncio.Event().wait()
            finally:
                events.append("worker_cancelled")

        async def runtime():
            coordinator.bind()
            async with session_resource():
                async with asyncio.TaskGroup() as group:
                    group.create_task(coordinator.wait())
                    group.create_task(background_worker())
                    await asyncio.sleep(0)
                    coordinator.signal()

        def on_shutdown():
            events.append("ui_quit")

        run_runtime(runtime, on_shutdown)

        self.assertEqual(
            events,
            ["session_enter", "worker_cancelled", "session_exit", "ui_quit"],
        )

    def test_normal_runtime_completion_does_not_quit_ui(self):
        events = []

        async def runtime():
            events.append("runtime_complete")

        run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, ["runtime_complete"])

    def test_unrelated_runtime_failure_is_not_converted_to_shutdown(self):
        events = []

        async def runtime():
            raise RuntimeError("provider failed")

        with self.assertRaisesRegex(RuntimeError, "provider failed"):
            run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, [])

    def test_mixed_shutdown_and_real_failure_group_is_not_swallowed(self):
        events = []

        async def runtime():
            raise BaseExceptionGroup(
                "mixed runtime failure",
                [RuntimeError("worker failed"), ShutdownSignal()],
            )

        with self.assertRaises(BaseExceptionGroup):
            run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, [])

    def test_production_runner_uses_the_post_unwind_boundary(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("    def runner():", source.index("def main():"))
        end = source.index("    threading.Thread(target=runner", start)
        runner = source[start:end]
        self.assertIn("run_runtime(jarvis.run, _on_runtime_shutdown)", runner)
        self.assertIn("runtime_stopped.set()", runner)
        self.assertIn("ui.request_app_quit()", runner)
        self.assertNotIn("asyncio.run(jarvis.run())", runner)


if __name__ == "__main__":
    unittest.main()
