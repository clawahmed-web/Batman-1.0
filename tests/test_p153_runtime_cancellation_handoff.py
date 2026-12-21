"""Root-task cancellation must unwind asyncio before the desktop UI quits."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import (
    ShutdownSignal,
    is_runtime_termination,
    run_runtime,
)


class RuntimeCancellationHandoffTests(unittest.TestCase):
    def test_root_cancellation_notifies_ui_after_coroutine_finalizer(self):
        events = []

        async def runtime():
            try:
                raise asyncio.CancelledError()
            finally:
                events.append("runtime_finalizer")

        run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, ["runtime_finalizer", "ui_quit"])

    def test_nested_cancellation_group_is_a_terminal_runtime_signal(self):
        events = []

        async def runtime():
            raise BaseExceptionGroup(
                "outer cancellation",
                [
                    ExceptionGroup(
                        "nested cancellation",
                        [asyncio.CancelledError(), asyncio.CancelledError()],
                    ),
                    BaseExceptionGroup("shutdown", [ShutdownSignal()]),
                ],
            )

        run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, ["ui_quit"])

    def test_mixed_cancellation_and_real_failure_is_not_swallowed(self):
        events = []

        async def runtime():
            raise BaseExceptionGroup(
                "mixed termination",
                [asyncio.CancelledError(), RuntimeError("worker failed")],
            )

        with self.assertRaises(BaseExceptionGroup):
            run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, [])

    def test_shutdown_and_cancellation_are_terminal_but_other_leaves_are_not(self):
        shutdown_and_cancel = BaseExceptionGroup(
            "terminal",
            [ShutdownSignal(), asyncio.CancelledError()],
        )
        mixed = BaseExceptionGroup(
            "mixed",
            [shutdown_and_cancel, ValueError("real failure")],
        )
        self.assertTrue(is_runtime_termination(ShutdownSignal()))
        self.assertTrue(is_runtime_termination(asyncio.CancelledError()))
        self.assertTrue(is_runtime_termination(shutdown_and_cancel))
        self.assertFalse(is_runtime_termination(mixed))
        self.assertFalse(is_runtime_termination(RuntimeError("ordinary failure")))

    def test_normal_completion_does_not_quit_ui(self):
        events = []

        async def runtime():
            events.append("complete")

        run_runtime(runtime, lambda: events.append("ui_quit"))
        self.assertEqual(events, ["complete"])


if __name__ == "__main__":
    unittest.main()
