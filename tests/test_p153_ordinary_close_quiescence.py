"""Ordinary close must wait for every owned worker to become quiescent."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import run_cleanup_steps, run_shutdown_gate


class OrdinaryCloseQuiescenceTests(unittest.TestCase):
    def test_audio_cleanup_failure_blocks_quiescence_but_all_steps_run(self):
        calls = []
        errors = []

        def retire_output():
            calls.append("output")
            raise RuntimeError("device still owned")

        def stop_liveness():
            calls.append("liveness")

        def stop_workers():
            calls.append("workers")
            return True

        self.assertFalse(
            run_cleanup_steps(
                retire_output,
                stop_liveness,
                stop_workers,
                on_error=errors.append,
            )
        )
        self.assertEqual(calls, ["output", "liveness", "workers"])
        self.assertEqual([str(error) for error in errors], ["device still owned"])

    def test_explicit_false_from_cleanup_step_blocks_quiescence(self):
        calls = []
        self.assertFalse(
            run_cleanup_steps(
                lambda: calls.append("audio") or False,
                lambda: calls.append("workers") or True,
            )
        )
        self.assertEqual(calls, ["audio", "workers"])

    def test_finish_retries_until_owned_resources_stop(self):
        attempts = []
        retries = []

        def finish():
            attempts.append(len(attempts) + 1)
            return len(attempts) == 3

        def wait_for_retry():
            retries.append(True)
            return True

        self.assertTrue(run_shutdown_gate(finish, wait_for_retry))
        self.assertEqual(attempts, [1, 2, 3])
        self.assertEqual(len(retries), 2)

    def test_finish_exception_is_reported_before_explicit_retry(self):
        errors = []
        attempts = []

        def finish():
            attempts.append(True)
            if len(attempts) == 1:
                raise RuntimeError("join failed")
            return True

        self.assertTrue(run_shutdown_gate(finish, lambda: True, errors.append))
        self.assertEqual(len(attempts), 2)
        self.assertEqual([str(error) for error in errors], ["join failed"])

    def test_no_retry_does_not_claim_quiescence(self):
        attempts = []
        self.assertFalse(
            run_shutdown_gate(
                lambda: attempts.append(True) or False,
                lambda: False,
            )
        )
        self.assertEqual(len(attempts), 1)

    def test_production_close_path_uses_quiescence_gate(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        ui = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        window = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("run_shutdown_gate(", main)
        self.assertIn("jarvis.finish,", main)
        self.assertIn("ui.show_runtime_shutdown_retry()", main)
        self.assertIn("ui.close_window()", main)
        self.assertIn("def set_runtime_shutdown_retry_handler(", ui)
        self.assertIn("def show_runtime_shutdown_retry(", ui)
        self.assertIn("def close_window(", ui)
        self.assertIn("def _show_runtime_shutdown_retry(", window)
        self.assertIn("if self._shutdown_retry_pending and not self._runtime_close_allowed:", window)
        self.assertIn("event.ignore()", window)

    def test_close_path_stops_ui_timers_after_the_shutdown_gate(self):
        window = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        body = window[window.index("    def closeEvent(self, event):"):
                      window.index("    def _request_runtime_close(self):")]
        gate = body.index("if not self._runtime_close_allowed:")
        timers = body.index("for name in (")
        runtime = body.index("runtime.close(wait=False)")
        self.assertLess(gate, timers)
        self.assertLess(timers, runtime)
        self.assertIn("task_panel.close()", body)
        self.assertLess(body.index("task_panel.close()"), runtime)

    def test_root_cancelled_error_is_reported_after_runtime_unwind(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        runner = main[main.index("    def runner():", main.index("def main():")):
                      main.index("    threading.Thread(target=runner", main.index("def main():"))]
        self.assertIn("except asyncio.CancelledError as e:", runner)
        self.assertIn("_report_runtime_failure(e)", runner)
        self.assertIn("runtime_stopped.set()", runner)


if __name__ == "__main__":
    unittest.main()
