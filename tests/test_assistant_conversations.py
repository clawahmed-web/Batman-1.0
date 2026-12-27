"""P201: session-scoped provider routing and atomic conversation turns."""
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from core.assistant_conversations import AssistantConversationService
from core.assistant_sessions import AssistantSessionRegistry


class FakeProvider:
    def __init__(self, *, fail=False, tool_call=False):
        self.calls = []
        self.lock = threading.Lock()
        self.fail = fail
        self.tool_call = tool_call

    async def chat(self, messages, tools=None, stream=False):
        with self.lock:
            self.calls.append([dict(item) for item in messages])
        if self.fail:
            raise RuntimeError("provider unavailable")
        if self.tool_call:
            yield {"tool_calls": [{"id": "unexpected"}]}
            return
        import asyncio
        await asyncio.sleep(0.02)
        last = messages[-1]["content"]
        yield {"text": "reply:" + last}


class AssistantConversationServiceTests(unittest.TestCase):
    def setUp(self):
        self.registry = AssistantSessionRegistry(
            lambda profile_id: profile_id in {"jarvis", "edith"},
            max_sessions=12,
            max_messages_per_session=20,
        )
        self.profiles = {
            "jarvis": SimpleNamespace(display_name="JARVIS", id="jarvis"),
            "edith": SimpleNamespace(display_name="EDITH", id="edith"),
        }
        self.provider = FakeProvider()
        self.service = AssistantConversationService(
            self.provider,
            self.registry,
            profile_loader=lambda: self.profiles,
            memory_loader=lambda profile_id: "private:" + profile_id,
            persona_builder=lambda profile: "persona:" + profile.id,
        )

    def test_sequential_turns_reuse_only_the_selected_session_history(self):
        session = self.registry.create("jarvis")
        self.service.respond(session.session_id, "jarvis", "first")
        updated = self.service.respond(session.session_id, "jarvis", "second")
        self.assertEqual(
            [(m.role, m.content) for m in updated.messages],
            [("user", "first"), ("assistant", "reply:first"),
             ("user", "second"), ("assistant", "reply:second")],
        )
        self.assertEqual(updated.title, "first")
        second_call = self.provider.calls[1]
        self.assertEqual([m["content"] for m in second_call[-3:]],
                         ["first", "reply:first", "second"])

    def test_two_sessions_of_same_assistant_keep_independent_context(self):
        first = self.registry.create("jarvis")
        second = self.registry.create("jarvis")
        self.service.respond(first.session_id, "jarvis", "alpha")
        self.service.respond(second.session_id, "jarvis", "beta")
        first_again = self.service.respond(first.session_id, "jarvis", "alpha-next")
        self.assertEqual([m.content for m in first_again.messages],
                         ["alpha", "reply:alpha", "alpha-next", "reply:alpha-next"])
        self.assertEqual([m.content for m in self.registry.get(second.session_id, profile_id="jarvis").messages],
                         ["beta", "reply:beta"])

    def test_different_profiles_receive_only_their_own_persona_and_memory(self):
        jarvis = self.registry.create("jarvis")
        edith = self.registry.create("edith")
        self.service.respond(jarvis.session_id, "jarvis", "hello")
        self.service.respond(edith.session_id, "edith", "hello")
        jarvis_system = self.provider.calls[0][0]["content"]
        edith_system = self.provider.calls[1][0]["content"]
        self.assertIn("persona:jarvis", jarvis_system)
        self.assertIn("private:jarvis", jarvis_system)
        self.assertNotIn("private:edith", jarvis_system)
        self.assertIn("persona:edith", edith_system)
        self.assertIn("private:edith", edith_system)
        self.assertNotIn("private:jarvis", edith_system)

    def test_parallel_sessions_do_not_mix_turns(self):
        sessions = [self.registry.create("jarvis") for _ in range(4)]
        def send(index):
            return self.service.respond(sessions[index].session_id, "jarvis", f"parallel-{index}")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(send, range(4)))
        self.assertEqual(len(results), 4)
        for index, result in enumerate(results):
            self.assertEqual([m.content for m in result.messages],
                             [f"parallel-{index}", f"reply:parallel-{index}"])
        self.assertEqual(len(self.provider.calls), 4)

    def test_cross_profile_session_access_is_rejected_before_provider_call(self):
        session = self.registry.create("jarvis")
        with self.assertRaises(KeyError):
            self.service.respond(session.session_id, "edith", "intrude")
        self.assertEqual(self.provider.calls, [])

    def test_provider_failure_does_not_append_a_partial_exchange(self):
        provider = FakeProvider(fail=True)
        service = AssistantConversationService(
            provider, self.registry,
            profile_loader=lambda: self.profiles,
            memory_loader=lambda _profile_id: "",
            persona_builder=lambda _profile: "persona",
        )
        session = self.registry.create("jarvis")
        with self.assertRaises(RuntimeError):
            service.respond(session.session_id, "jarvis", "do not lose me")
        self.assertEqual(self.registry.get(session.session_id, profile_id="jarvis").messages, ())

    def test_clear_history_serializes_with_provider_turn_and_preserves_session(self):
        session = self.registry.create("jarvis", title="Keep name")
        self.service.respond(session.session_id, "jarvis", "first turn")
        cleared = self.service.clear_history(session.session_id, "jarvis")
        self.assertEqual(cleared.session_id, session.session_id)
        self.assertEqual(cleared.title, "Keep name")
        self.assertEqual(cleared.messages, ())
        self.assertEqual(len(self.provider.calls), 1)

    def test_unexpected_tool_calls_are_not_executed_or_stored(self):
        provider = FakeProvider(tool_call=True)
        service = AssistantConversationService(
            provider, self.registry,
            profile_loader=lambda: self.profiles,
            memory_loader=lambda _profile_id: "",
            persona_builder=lambda _profile: "persona",
        )
        session = self.registry.create("jarvis")
        with self.assertRaisesRegex(RuntimeError, "unsupported tool call"):
            service.respond(session.session_id, "jarvis", "try tool")
        self.assertEqual(self.registry.get(session.session_id, profile_id="jarvis").messages, ())

    def test_atomic_exchange_does_not_store_half_a_turn_at_capacity(self):
        registry = AssistantSessionRegistry(lambda value: value == "jarvis",
                                            max_messages_per_session=2)
        session = registry.create("jarvis")
        with self.assertRaises(ValueError):
            registry.append_exchange(session.session_id, "jarvis", "user", " ")
        self.assertEqual(registry.get(session.session_id, profile_id="jarvis").messages, ())
        updated = registry.append_exchange(session.session_id, "jarvis", "hello", "world")
        self.assertEqual([m.content for m in updated.messages], ["hello", "world"])
        with self.assertRaises(RuntimeError):
            registry.append_exchange(session.session_id, "jarvis", "next", "reply")
        self.assertEqual(len(registry.get(session.session_id, profile_id="jarvis").messages), 2)

    def test_empty_or_oversized_input_is_rejected_before_provider_call(self):
        session = self.registry.create("jarvis")
        for value in (" ", "x" * 16001, None):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValueError):
                    self.service.respond(session.session_id, "jarvis", value)
        self.assertEqual(self.provider.calls, [])


if __name__ == "__main__":
    unittest.main()
