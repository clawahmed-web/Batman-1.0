"""A cancelled top-level runtime must leave the HUD with a recovery path."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import run_runtime


class RuntimeCancellationReportingTests(unittest.TestCase):
    def test_cancellation_propagates_only_after_async_cleanup_finishes(self):
        events = []

        async def runtime():
            try:
                asyncio.current_task().cancel()
                await asyncio.sleep(0)
            finally:
                events.append("runtime_finalizer")

        def on_shutdown():
            events.append("shutdown_callback")

        with self.assertRaises(asyncio.CancelledError):
            run_runtime(runtime, on_shutdown)

        self.assertEqual(events, ["runtime_finalizer"])

    def test_production_runner_catches_cancelled_error_separately(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("    def runner():", source.index("def main():"))
        end = source.index("    threading.Thread(target=runner", start)
        runner = source[start:end]
        self.assertIn("except asyncio.CancelledError as e:", runner)
        self.assertIn("_report_runtime_failure(e)", runner)
        self.assertIn("except KeyboardInterrupt:", runner)
        self.assertIn("except Exception as e:", runner)

    def test_cancelled_runtime_uses_same_safe_stopped_ui_reporting(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index(
            "        def _report_runtime_failure(",
            source.index("    def runner():", source.index("def main():")),
        )
        end = source.index("        try:\n            run_runtime", start)
        reporter = source[start:end]
        self.assertIn("runtime_stopped.set()", reporter)
        self.assertIn("ui.report_runtime_failure(error)", reporter)
        self.assertIn("runtime failure notice unavailable", reporter)
        self.assertNotIn("str(error)", reporter)


if __name__ == "__main__":
    unittest.main()
