"""Voice-triggered shutdown must unwind the session before process exit."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / "app" / "main.py").read_text(encoding="utf-8")


class GracefulVoiceShutdownTests(unittest.TestCase):
    def test_main_module_parses(self):
        ast.parse(MAIN)

    def test_shutdown_signal_recurses_through_taskgroup_exception_groups(self):
        start = MAIN.index("def _is_shutdown_signal(")
        end = MAIN.index("\n\nclass _ReconnectSignal", start)
        helper = MAIN[start:end]
        self.assertIn("isinstance(exc, _ShutdownSignal)", helper)
        self.assertIn("isinstance(exc, BaseExceptionGroup)", helper)
        self.assertIn("_is_shutdown_signal(sub)", helper)

    def test_shutdown_watcher_is_owned_by_the_session_taskgroup(self):
        watcher = MAIN[MAIN.index("    async def _watch_shutdown"):MAIN.index("    async def _watch_reconnect")]
        self.assertIn("await self._shutdown_event.wait()", watcher)
        self.assertIn("raise _ShutdownSignal()", watcher)
        task_group = MAIN[MAIN.index("asyncio.TaskGroup() as tg"):MAIN.index("except KeyboardInterrupt:", MAIN.index("asyncio.TaskGroup() as tg"))]
        self.assertIn("tg.create_task(self._watch_shutdown())", task_group)

    def test_shutdown_tool_finishes_goodbye_and_summary_then_signals(self):
        start = MAIN.index("                async def _do_shutdown():")
        end = MAIN.index("                self._keep_task(asyncio.create_task(_do_shutdown()))", start)
        block = MAIN[start:end]
        self.assertIn("await asyncio.gather(_goodbye(), self._wrap_up())", block)
        self.assertIn("self._shutdown_requested = True", block)
        self.assertIn("self._shutdown_event.set()", block)
        self.assertNotIn("_stop_engines()", block)
        self.assertNotIn("_exit_process(", block)

    def test_repeated_shutdown_requests_are_coalesced(self):
        start = MAIN.index('            elif name == "shutdown_jarvis":')
        end = MAIN.index("            elif self._action_registry.has(name):", start)
        block = MAIN[start:end]
        self.assertIn("if self._shutdown_started:", block)
        self.assertIn('self.ui.write_log("SYS: Shutdown is already in progress.")', block)
        self.assertIn("self._shutdown_started = True", block)
        self.assertEqual(block.count("asyncio.create_task(_do_shutdown())"), 1)

    def test_supervisor_propagates_shutdown_as_control_flow(self):
        start = MAIN.index("            except BaseException as e:", MAIN.index("async def run(self):"))
        end = MAIN.index("                # Voluntary reconnect", start)
        block = MAIN[start:end]
        self.assertIn("if contains_cancellation(e):", block)
        self.assertIn("if _is_shutdown_signal(e):", block)
        self.assertIn("raise _ShutdownSignal() from None", block)

    def test_runner_quits_ui_only_after_asyncio_run_has_unwound(self):
        start = MAIN.index("    def runner():", MAIN.index("def main():"))
        end = MAIN.index("    threading.Thread(target=runner", start)
        block = MAIN[start:end]
        self.assertLess(block.index("asyncio.run(jarvis.run())"), block.index("except _ShutdownSignal:"))
        self.assertLess(block.index("runtime_stopped.set()"), block.index("ui.root.quit()"))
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
