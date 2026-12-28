"""Guarded in-app restart must clean up before process handoff."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SafeRuntimeRestartTests(unittest.TestCase):
    def test_restart_action_is_hidden_until_runtime_failure(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn('QPushButton("↻  RESTART BATMAN")', source)
        self.assertIn("self._runtime_restart_btn.hide()", source)
        self.assertIn("self._runtime_failure_sig.connect(self._show_runtime_failure)", source)
        self.assertIn("self._runtime_restart_btn.show()", source)
        self.assertIn("self._runtime_restart_btn.clicked.connect(self._request_runtime_restart)", source)

    def test_restart_slot_requires_a_controller_and_disables_duplicate_clicks(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        start = source.index("    def _request_runtime_restart(")
        end = source.index("    def _show_content(", start)
        method = source[start:end]
        self.assertIn("callable(callback)", method)
        self.assertIn("self._runtime_restart_btn.setEnabled(False)", method)
        self.assertIn("callback()", method)

    def test_ui_sends_only_exception_type_and_exposes_handler(self):
        source = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        self.assertIn("def set_runtime_restart_handler(self, callback)", source)
        self.assertIn("self._win.on_runtime_restart = callback", source)
        self.assertIn("self._win._runtime_failure_sig.emit(error_type)", source)
        start = source.index("    def report_runtime_failure(")
        end = source.index("    def wait_for_api_key(", start)
        method = source[start:end]
        self.assertNotIn("str(error)", method)
        self.assertNotIn("{error}", method)

    def test_restart_is_gated_until_async_runtime_has_unwound(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        callback = source[source.index("    def request_runtime_restart():"):source.index("    ui.set_runtime_restart_handler")]
        self.assertIn("if not runtime_stopped.is_set():", callback)
        runner = source[source.index("    def runner():"):source.index("    threading.Thread(target=runner")]
        self.assertIn("run_runtime(jarvis.run, _on_runtime_shutdown)", runner)
        callback_start = runner.index("def _on_runtime_shutdown():")
        callback_end = runner.index("try:", callback_start)
        shutdown_callback = runner[callback_start:callback_end]
        self.assertIn("runtime_stopped.set()", shutdown_callback)
        self.assertIn("ui.request_app_quit()", shutdown_callback)
        self.assertIn("except asyncio.CancelledError as e:", runner)
        self.assertIn("except Exception as e:", runner)
        self.assertIn("_report_runtime_failure(e)", runner)
        failure_start = runner.index("def _report_runtime_failure(error: BaseException) -> None:")
        failure_handler = runner[failure_start:]
        self.assertIn("ui.report_runtime_failure(error)", failure_handler)
        self.assertIn("runtime_stopped.set()", failure_handler)
        self.assertIn("if close_requested.is_set():", failure_handler)
        self.assertIn("ui.allow_runtime_close()", failure_handler)

    def test_cleanup_precedes_new_process_and_process_exit(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        finish = source.index("jarvis.finish()")
        launch = source.index("_subprocess.Popen(")
        exit_process = source.index("_exit_process(0)", launch)
        self.assertLess(finish, launch)
        self.assertLess(launch, exit_process)
        self.assertIn("close_fds=True", source[launch:exit_process])
        handoff = source[source.index("while restart_requested.is_set():"):]
        self.assertLess(handoff.index("_run_exit_handlers()"), handoff.index("_subprocess.Popen("))
        self.assertIn("ui.request_app_quit()", source)
        self.assertGreaterEqual(source.count("ui.root.mainloop()"), 2)

    def test_restart_command_supports_source_and_frozen_builds(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("def _restart_command()")
        end = source.index("\n\ndef main():", start)
        method = source[start:end]
        self.assertIn("getattr(sys, \"frozen\", False)", method)
        self.assertIn("sys.executable", method)
        self.assertIn("sys.argv[1:]", method)
        self.assertIn("Path(sys.argv[0]).resolve()", method)

    def test_failed_handoff_restores_restart_action(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("Restart could not start", source)
        self.assertIn("ui.set_runtime_restart_enabled(True)", source)
        self.assertIn("ui.root.mainloop()", source)


    def test_pending_profile_has_a_confirmed_apply_and_restart_action(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn('QPushButton("APPLY & RESTART", w)', source)
        self.assertIn('setObjectName("applyAssistantProfileButton")', source)
        self.assertIn("self._profile_apply_btn.setVisible(pending)", source)
        self.assertIn("self._profile_apply_btn.clicked.connect(self._request_profile_restart)", source)
        start = source.index("    def _request_profile_restart(")
        end = source.index("    def _open_create_profile(", start)
        method = source[start:end]
        self.assertIn("QMessageBox.question(", method)
        self.assertIn("QMessageBox.StandardButton.Yes", method)
        self.assertIn("callable(callback)", method)
        self.assertIn("accepted = callback()", method)
        self.assertIn("if accepted is False:", method)

    def test_ui_exposes_the_profile_restart_controller_and_recovery(self):
        source = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        self.assertIn("def set_profile_restart_handler(self, callback)", source)
        self.assertIn("self._win.on_profile_restart = callback", source)
        self.assertIn("def set_profile_restart_enabled(self, enabled: bool)", source)
        self.assertIn("self._win._profile_restart_enabled_sig.emit(bool(enabled))", source)
        window = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("_profile_restart_enabled_sig = pyqtSignal(bool)", window)
        self.assertIn("_profile_restart_enabled_sig.connect(self._profile_apply_btn.setEnabled)", window)

    def test_profile_restart_requests_graceful_shutdown_before_process_handoff(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("profile_restart_requested = threading.Event()", source)
        start = source.index("    def request_profile_restart():")
        end = source.index("    ui.set_profile_restart_handler(request_profile_restart)", start)
        callback = source[start:end]
        self.assertIn("close_requested.is_set()", callback)
        self.assertIn("jarvis.request_shutdown()", callback)
        self.assertIn("profile_restart_requested.set()", callback)
        self.assertIn("return False", callback)
        self.assertIn("except Exception as exc:", callback)
        self.assertIn("profile_restart_requested.clear()", callback)
        close_start = source.index("    def request_runtime_close():")
        close_end = source.index("    ui.set_runtime_close_handler", close_start)
        close_handler = source[close_start:close_end]
        self.assertIn("profile_restart_requested.clear()", close_handler)
        self.assertIn("cancel_profile_restart = profile_restart_requested.is_set()", close_handler)
        self.assertIn("restart_requested.clear()", close_handler)
        shutdown_start = source.index("        def _on_runtime_shutdown():")
        shutdown_end = source.index("        def _report_runtime_failure", shutdown_start)
        shutdown = source[shutdown_start:shutdown_end]
        self.assertIn("if profile_restart_requested.is_set():", shutdown)
        self.assertIn("restart_requested.set()", shutdown)
        self.assertIn("ui.allow_runtime_close()", shutdown)
        handoff = source[source.index("    while restart_requested.is_set():"):]
        self.assertLess(handoff.index("jarvis.finish()"), handoff.index("_subprocess.Popen("))
        self.assertLess(handoff.index("_run_exit_handlers()"), handoff.index("_subprocess.Popen("))

    def test_profile_restart_failure_restores_the_apply_action(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        failure_start = source.index("        def _report_runtime_failure(error: BaseException) -> None:")
        runner_end = source.index("    threading.Thread(target=runner", failure_start)
        failure = source[failure_start:runner_end]
        self.assertIn("profile_restart_requested.clear()", failure)
        self.assertIn("ui.set_profile_restart_enabled(True)", failure)
        self.assertIn('"Restart waiting for background cleanup"', source)
        self.assertIn('"Restart could not start"', source)
        self.assertGreaterEqual(source.count("ui.set_profile_restart_enabled(True)"), 3)


if __name__ == "__main__":
    unittest.main()
