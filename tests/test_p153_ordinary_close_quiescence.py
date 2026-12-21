"""Ordinary window close must not bypass background resource quiescence."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.runtime_shutdown import run_shutdown_gate


class OrdinaryCloseQuiescenceTests(unittest.TestCase):
    def test_finish_is_retried_until_all_owned_resources_stop(self):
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

    def test_finish_exception_is_reported_and_requires_explicit_retry(self):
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

    def test_no_retry_means_gate_does_not_claim_quiescence(self):
        attempts = []
        self.assertFalse(
            run_shutdown_gate(
                lambda: attempts.append(True) or False,
                lambda: False,
            )
        )
        self.assertEqual(len(attempts), 1)

    def test_production_exit_path_uses_the_quiescence_gate(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        ui = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        window = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("run_shutdown_gate(", main)
        self.assertIn("jarvis.finish,", main)
        self.assertIn("ui.show_runtime_shutdown_retry()", main)
        self.assertIn("ui.close_window()", main)
        self.assertIn("def set_runtime_close_handler(", ui)
        self.assertIn("def set_runtime_shutdown_retry_handler(", ui)
        self.assertIn("def _show_runtime_shutdown_retry(", window)
        self.assertIn("if self._shutdown_retry_pending and not self._allow_close:", window)
        self.assertIn("self.on_runtime_close()", window)
        self.assertIn("event.ignore()", window)


if __name__ == "__main__":
    unittest.main()
