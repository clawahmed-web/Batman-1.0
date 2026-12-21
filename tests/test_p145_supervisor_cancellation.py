"""Cancellation must propagate through the reconnect supervisor boundary."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.supervisor_errors import contains_cancellation


class CancellationClassificationTests(unittest.TestCase):
    def test_direct_task_cancellation_is_detected(self):
        self.assertTrue(contains_cancellation(asyncio.CancelledError()))

    def test_nested_base_exception_group_cancellation_is_detected(self):
        nested = BaseExceptionGroup(
            "outer",
            [RuntimeError("provider failed"), BaseExceptionGroup(
                "inner", [asyncio.CancelledError()]
            )],
        )
        self.assertTrue(contains_cancellation(nested))

    def test_unrelated_exception_group_is_not_cancellation(self):
        group = ExceptionGroup("provider", [TimeoutError("timed out"), OSError("offline")])
        self.assertFalse(contains_cancellation(group))

    def test_keyboard_interrupt_and_system_exit_are_not_misclassified(self):
        self.assertFalse(contains_cancellation(KeyboardInterrupt()))
        self.assertFalse(contains_cancellation(SystemExit(0)))

    def test_production_supervisor_checks_cancellation_before_reconnect_logic(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        guard = source.index("if contains_cancellation(e):")
        reconnect = source.index("if _is_reconnect_signal(e):", guard)
        self.assertLess(guard, reconnect)
        self.assertIn("from core.supervisor_errors import contains_cancellation", source)

    def test_cancelled_error_is_not_classified_as_retryable(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("if contains_cancellation(e):", source)
        self.assertLess(
            source.index("if contains_cancellation(e):"),
            source.index('if classify_failure(e) == "transient":'),
        )
        self.assertNotIn('"CancelledError"', source)


if __name__ == "__main__":
    unittest.main()
