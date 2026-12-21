"""Voice-triggered shutdown must unwind the session before process exit."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
COORDINATOR = (ROOT / "app" / "core" / "runtime_shutdown.py").read_text(encoding="utf-8")


class GracefulVoiceShutdownTests(unittest.TestCase):
    def test_main_module_parses(self):
        ast.parse(MAIN)

    def test_shutdown_signal_recurses_through_taskgroup_exception_groups(self):
        self.assertIn("def is_shutdown_signal(exc: BaseException)", COORDINATOR)
        self.assertIn("isinstance(exc, ShutdownSignal)", COORDINATOR)
        self.assertIn("isinstance(exc, BaseExceptionGroup)", COORDINATOR)
        self.assertIn("is_shutdown_signal(child)", COORDINATOR)

    def test_shutdown_watcher_is_owned_by_the_session_taskgroup(self):
        start = MAIN.index("    async def _watch_shutdown")
        end = MAIN.index("    def request_shutdown", start)
        watcher = MAIN[start:end]
        self.assertIn("await self._shutdown_coordinator.wait()", watcher)
        task_group_start = MAIN.index("asyncio.TaskGroup() as tg")
        task_group_end = MAIN.index("except KeyboardInterrupt:", task_group_start)
        task_group = MAIN[task_group_start:task_group_end]
        self.assertIn("tg.create_task(self._watch_shutdown())", task_group)

    def test_voice_tool_requests_the_shared_shutdown_sequence(self):
        start = MAIN.index('            elif name == "shutdown_jarvis":')
        end = MAIN.index("            elif self._action_registry.has(name):", start)
        block = MAIN[start:end]
        self.assertIn("if not self._start_shutdown():", block)
        self.assertIn('self.ui.write_log("SYS: Shutdown is already in progress.")', block)
        self.assertNotIn("_stop_engines()", block)
        self.assertNotIn("_exit_process(", block)
        self.assertNotIn("asyncio.create_task(_do_shutdown())", block)

    def test_shared_shutdown_sequence_finishes_goodbye_and_summary_then_signals(self):
        start = MAIN.index("    async def _complete_shutdown(self) -> None:")
        end = MAIN.index("    async def _watch_reconnect", start)
        block = MAIN[start:end]
        self.assertIn("await complete_shutdown_sequence(", block)
        self.assertIn("self._shutdown_requested = True", block)
        self.assertIn("goodbye", block)
        self.assertIn("self._wrap_up", block)
        self.assertIn("return_exceptions=True", COORDINATOR)
        self.assertIn("finally:", COORDINATOR)
        self.assertIn("coordinator.signal()", COORDINATOR)

    def test_repeated_shutdown_requests_are_coalesced(self):
        start = MAIN.index("    def _start_shutdown(self) -> bool:")
        end = MAIN.index("    async def _complete_shutdown", start)
        block = MAIN[start:end]
        self.assertIn("if not self._shutdown_coordinator.begin():", block)
        self.assertIn("self._keep_task(asyncio.create_task(self._complete_shutdown()))", block)

    def test_supervisor_propagates_shutdown_as_control_flow(self):
        start = MAIN.index("            except BaseException as e:", MAIN.index("async def run(self):"))
        end = MAIN.index("                # Voluntary reconnect", start)
        block = MAIN[start:end]
        self.assertIn("if contains_cancellation(e):", block)
        self.assertIn("if is_shutdown_signal(e):", block)
        self.assertIn("raise ShutdownSignal() from None", block)

    def test_runner_quits_ui_only_after_asyncio_run_has_unwound(self):
        start = MAIN.index("    def runner():", MAIN.index("def main():"))
        end = MAIN.index("    threading.Thread(target=runner", start)
        block = MAIN[start:end]
        self.assertIn("run_runtime(jarvis.run, _on_runtime_shutdown)", block)
        callback_start = block.index("def _on_runtime_shutdown():")
        callback_end = block.index("try:", callback_start)
        callback = block[callback_start:callback_end]
        self.assertLess(callback.index("runtime_stopped.set()"), callback.index("ui.request_app_quit()"))
        self.assertNotIn("ui.report_runtime_failure(e)", block[:block.index("except KeyboardInterrupt:")])

    def test_finish_runs_after_mainloop_returns_and_before_process_exit(self):
        start = MAIN.index("def main():")
        end = MAIN.index('if __name__ == "__main__":', start)
        block = MAIN[start:end]
        self.assertLess(block.index("ui.root.mainloop()"), block.index("jarvis.finish()"))
        self.assertLess(block.index("jarvis.finish()"), block.index("_exit_process(0)"))

    def test_shutdown_summary_is_not_scheduled_twice(self):
        self.assertIn(
            "if len(self._session_log) >= 3 and not self._shutdown_requested:",
            MAIN,
        )


if __name__ == "__main__":
    unittest.main()
