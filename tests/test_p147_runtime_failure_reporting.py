"""Stopped-runtime reporting must be visible and avoid leaking exception details."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RuntimeFailureReportingTests(unittest.TestCase):
    def test_worker_runner_catches_non_transient_runtime_exit(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        runner = source[source.index("    def runner():"):source.index("    threading.Thread(target=runner")]
        self.assertIn("asyncio.run(jarvis.run())", runner)
        self.assertIn("except Exception as e:", runner)
        self.assertIn("ui.report_runtime_failure(e)", runner)
        self.assertIn("traceback.print_exc()", runner)

    def test_ui_reports_stopped_runtime_and_manual_recovery_steps(self):
        source = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        self.assertIn("def report_runtime_failure(self, error: BaseException)", source)
        self.assertIn("Assistant runtime stopped", source)
        self.assertIn("close and reopen BATMAN", source)
        self.assertIn('self.set_state("SLEEPING")', source)
        self.assertIn("self.show_content(title, detail)", source)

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
        self.assertIn("close and reopen BATMAN", source)


if __name__ == "__main__":
    unittest.main()
