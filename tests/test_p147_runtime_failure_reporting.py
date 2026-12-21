"""Stopped-runtime reporting must be visible and avoid leaking exception details."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RuntimeFailureReportingTests(unittest.TestCase):
    def test_worker_runner_catches_non_transient_runtime_exit(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        runner = source[source.index("    def runner():"):source.index("    threading.Thread(target=runner")]
        self.assertIn("run_runtime(jarvis.run, _on_runtime_shutdown)", runner)
        self.assertIn("except Exception as e:", runner)
        failure_start = runner.index("def _report_runtime_failure(error: BaseException) -> None:")
        failure_handler = runner[failure_start:]
        self.assertIn("ui.report_runtime_failure(error)", failure_handler)
        self.assertIn("traceback.print_exception(type(error), error, error.__traceback__)", failure_handler)
        self.assertIn("except asyncio.CancelledError as e:", runner)
        self.assertIn("_report_runtime_failure(e)", runner)
        self.assertIn("except Exception as e:", runner)

    def test_ui_reports_stopped_runtime_and_manual_recovery_steps(self):
        source = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        self.assertIn("def report_runtime_failure(self, error: BaseException)", source)
        self.assertIn('self.set_state("SLEEPING")', source)
        self.assertIn('self._win._runtime_failure_sig.emit(error_type)', source)
        window = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("Assistant runtime stopped", window)
        self.assertIn("RESTART BATMAN", window)

    def test_exception_payload_is_not_copied_into_hud_notice(self):
        source = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        start = source.index("    def report_runtime_failure(")
        end = source.index("    def wait_for_api_key(", start)
        method = source[start:end]
        self.assertNotIn("str(error)", method)
        self.assertNotIn("{error}", method)
        self.assertIn("type(error).__name__", method)

    def test_reporting_fallback_keeps_runtime_state_visible(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("runtime failure notice unavailable", source)
        self.assertIn('ui.set_state("SLEEPING")', source)
        self.assertIn("restart is available", source)


if __name__ == "__main__":
    unittest.main()
