import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths
from core.agent_hub import AgentEnvelope, AgentHub
from core.agent_runtime import AgentTaskRuntime
from core.assistant_profiles import initialize_profiles
from core.assistant_dispatch import AssistantDispatcher


class FakeLLM:
    def __init__(self):
        self.calls = []

    async def chat(self, messages, tools=None, *, stream=True):
        self.calls.append([dict(row) for row in messages])
        yield {"text": f"reply-{len(self.calls)}"}


class AssistantDispatcherTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(root)}).start()
        initialize_profiles()
        self.llm = FakeLLM()
        self.dispatcher = AssistantDispatcher(self.llm, history_turns=2)

    def dispatch(self, recipient, task, sender="jarvis"):
        return self.dispatcher._handler(AgentEnvelope(
            sender, recipient, "task", {"task": task}
        ))

    def test_registers_all_builtin_profiles_with_bounded_runtime(self):
        hub = AgentHub()
        runtime = AgentTaskRuntime(hub, max_workers=2, max_outstanding=6)
        self.addCleanup(runtime.close)
        registered = self.dispatcher.register(runtime)
        self.assertEqual(registered, (
            "alfred", "edith", "friday", "jarvis", "karen", "ultron", "vision"
        ))
        self.assertEqual(hub.registered_profiles(), registered)

    def test_context_is_isolated_between_assistants(self):
        self.dispatch("edith", "EDITH secret task")
        self.dispatch("friday", "FRIDAY separate task")
        self.dispatch("edith", "Continue EDITH")
        edith_call = self.llm.calls[2]
        friday_call = self.llm.calls[1]
        self.assertIn("EDITH secret task", str(edith_call))
        self.assertNotIn("FRIDAY separate task", str(edith_call))
        self.assertIn("FRIDAY separate task", str(friday_call))
        self.assertNotIn("EDITH secret task", str(friday_call))
        self.assertEqual(self.dispatcher.context_size("edith"), 4)
        self.assertEqual(self.dispatcher.context_size("friday"), 2)

    def test_prompt_uses_recipient_persona_and_its_memory_only(self):
        from memory import memory_manager
        memory_manager.update_memory(
            {"notes": {"private": {"value": "EDITH_PRIVATE_MARKER"}}}, "edith"
        )
        memory_manager.update_memory(
            {"notes": {"private": {"value": "FRIDAY_PRIVATE_MARKER"}}}, "friday"
        )
        self.dispatch("edith", "Summarize my notes")
        system = self.llm.calls[0][0]["content"]
        self.assertIn("EDITH", system)
        self.assertIn("EDITH_PRIVATE_MARKER", system)
        self.assertNotIn("FRIDAY_PRIVATE_MARKER", system)

    def test_rejects_non_task_and_invalid_payload(self):
        with self.assertRaisesRegex(ValueError, "task envelopes only"):
            self.dispatcher._handler(AgentEnvelope(
                "jarvis", "edith", "message", {"task": "hello"}
            ))
        for payload in ({}, {"task": ""}, {"task": "x" * 8001}, {"task": 7}):
            with self.assertRaises(ValueError):
                self.dispatcher._handler(AgentEnvelope(
                    "jarvis", "edith", "task", payload
                ))
        self.assertEqual(self.llm.calls, [])

    def test_provider_tool_calls_fail_closed(self):
        class ToolLLM:
            async def chat(self, messages, tools=None, *, stream=True):
                yield {"tool_calls": [{"name": "open_app", "arguments": {}}]}
        dispatcher = AssistantDispatcher(ToolLLM())
        with self.assertRaisesRegex(RuntimeError, "unsupported tool call"):
            dispatcher._handler(AgentEnvelope(
                "jarvis", "edith", "task", {"task": "Open an application"}
            ))

    def test_clear_context_only_clears_requested_profile(self):
        self.dispatch("edith", "EDITH context")
        self.dispatch("friday", "FRIDAY context")
        self.dispatcher.clear_context("edith")
        self.assertEqual(self.dispatcher.context_size("edith"), 0)
        self.assertEqual(self.dispatcher.context_size("friday"), 2)


    def test_different_assistants_execute_concurrently_with_private_memory(self):
        import threading
        from core.agent_runtime import AgentTaskRuntime

        class BarrierLLM:
            def __init__(self):
                self.lock = threading.Lock()
                self.entered = set()
                self.both_entered = threading.Event()
                self.release = threading.Event()
                self.calls = []

            async def chat(self, messages, tools=None, *, stream=False):
                task = messages[-1]["content"]
                with self.lock:
                    self.entered.add(task)
                    self.calls.append([dict(row) for row in messages])
                    if len(self.entered) == 2:
                        self.both_entered.set()
                if not self.release.wait(3):
                    raise TimeoutError("cross-assistant concurrency barrier timed out")
                yield {"text": f"completed-{task}"}

        from memory import memory_manager
        memory_manager.update_memory(
            {"notes": {"private": {"value": "EDITH_ONLY_MARKER"}}}, "edith"
        )
        memory_manager.update_memory(
            {"notes": {"private": {"value": "FRIDAY_ONLY_MARKER"}}}, "friday"
        )
        llm = BarrierLLM()
        dispatcher = AssistantDispatcher(llm)
        runtime = AgentTaskRuntime(AgentHub(), max_workers=2, max_outstanding=3)
        dispatcher.register(runtime)
        self.addCleanup(lambda: (llm.release.set(), runtime.close(wait=True)))

        def approved(**kwargs):
            def worker():
                try:
                    result = kwargs["run"]()
                except Exception as exc:
                    result = f"It failed: {exc}"
                kwargs["report"](result)
            threading.Thread(target=worker, daemon=True).start()
            return "allowed_by_grant"

        with patch("core.agent_hub.permissions.request_share", side_effect=approved):
            edith = runtime.submit(
                "jarvis", "edith", {"task": "EDITH TASK"},
                title="EDITH task", detail="Run in EDITH context",
            )
            friday = runtime.submit(
                "jarvis", "friday", {"task": "FRIDAY TASK"},
                title="FRIDAY task", detail="Run in FRIDAY context",
            )

        self.assertTrue(
            llm.both_entered.wait(2),
            "EDITH and FRIDAY should execute at the same time on separate workers",
        )
        llm.release.set()
        self.assertEqual(edith.future.result(timeout=3), "completed-EDITH TASK")
        self.assertEqual(friday.future.result(timeout=3), "completed-FRIDAY TASK")
        self.assertEqual(dispatcher.context_size("edith"), 2)
        self.assertEqual(dispatcher.context_size("friday"), 2)

        prompts = {rows[-1]["content"]: rows[0]["content"] for rows in llm.calls}
        self.assertIn("EDITH_ONLY_MARKER", prompts["EDITH TASK"])
        self.assertNotIn("FRIDAY_ONLY_MARKER", prompts["EDITH TASK"])
        self.assertIn("FRIDAY_ONLY_MARKER", prompts["FRIDAY TASK"])
        self.assertNotIn("EDITH_ONLY_MARKER", prompts["FRIDAY TASK"])


if __name__ == "__main__":
    unittest.main()
