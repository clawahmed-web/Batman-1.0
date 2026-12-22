"""P208.2: registry-level automatic persistence and restart restoration."""
import tempfile
import unittest
from pathlib import Path

from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry


class AutomaticSessionPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = AssistantSessionStore(Path(self.temp.name) / "sessions")
        self.profiles = ("jarvis", "edith")

    def registry(self, store=None):
        return AssistantSessionRegistry(
            lambda profile: profile in self.profiles,
            max_sessions=16,
            max_messages_per_session=20,
            store=store,
            restore_profiles=self.profiles if store is not None else None,
        )

    def test_create_and_every_session_mutation_survive_registry_restart(self):
        first = self.registry(self.store)
        session = first.create("jarvis", title="Project")
        first.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        first.rename(session.session_id, profile_id="jarvis", title="Renamed")
        first.set_pinned(session.session_id, profile_id="jarvis", pinned=True)
        first.close(session.session_id, profile_id="jarvis")

        restarted = self.registry(self.store)
        restored = restarted.get(session.session_id, profile_id="jarvis")
        self.assertEqual(restored.title, "Renamed")
        self.assertTrue(restored.pinned)
        self.assertIsNotNone(restored.closed_at)
        self.assertEqual(
            [(message.role, message.content) for message in restored.messages],
            [("user", "Question"), ("assistant", "Answer")],
        )

    def test_append_message_is_durable(self):
        registry = self.registry(self.store)
        session = registry.create("jarvis")
        registry.append_message(session.session_id, "jarvis", "user", "Draft saved")
        restarted = self.registry(self.store)
        restored = restarted.get(session.session_id, profile_id="jarvis")
        self.assertEqual([(item.role, item.content) for item in restored.messages],
                         [("user", "Draft saved")])

    def test_failed_exchange_write_rolls_back_existing_session(self):
        registry = self.registry()
        session = registry.create("jarvis")

        class FailingStore:
            def save(self, _profile, _sessions):
                raise OSError("disk unavailable")

        registry._store = FailingStore()
        with self.assertRaisesRegex(RuntimeError, "exchange was not accepted"):
            registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        self.assertEqual(registry.get(session.session_id, profile_id="jarvis").messages, ())

    def test_clear_history_and_delete_are_durable_and_profile_scoped(self):
        registry = self.registry(self.store)
        jarvis = registry.create("jarvis")
        edith = registry.create("edith")
        registry.append_exchange(jarvis.session_id, "jarvis", "J", "J reply")
        registry.append_exchange(edith.session_id, "edith", "E", "E reply")
        registry.clear_history(jarvis.session_id, profile_id="jarvis")

        restarted = self.registry(self.store)
        self.assertEqual(restarted.get(jarvis.session_id, profile_id="jarvis").messages, ())
        self.assertEqual(len(restarted.get(edith.session_id, profile_id="edith").messages), 2)
        self.assertTrue(restarted.delete(jarvis.session_id, profile_id="jarvis"))

        again = self.registry(self.store)
        self.assertEqual(again.list_sessions(profile_id="jarvis"), ())
        self.assertEqual(len(again.list_sessions(profile_id="edith")), 1)

    def test_no_snapshot_is_created_until_a_mutation_occurs(self):
        self.assertFalse(Path(self.temp.name, "sessions").exists())
        self.registry(self.store)
        self.assertFalse(Path(self.temp.name, "sessions").exists())

    def test_failed_disk_write_rolls_back_the_in_memory_mutation(self):
        class FailingStore:
            def load(self, _profile):
                return ()

            def save(self, _profile, _sessions):
                raise OSError("disk unavailable")

        registry = self.registry(FailingStore())
        with self.assertRaisesRegex(RuntimeError, "no session was created"):
            registry.create("jarvis")
        self.assertEqual(registry.total_sessions, 0)

    def test_restore_rejects_sessions_beyond_runtime_capacity(self):
        source = self.registry(self.store)
        for _ in range(3):
            source.create("jarvis")
        with self.assertRaisesRegex(RuntimeError, "capacity"):
            AssistantSessionRegistry(
                lambda profile: profile == "jarvis",
                max_sessions=2,
                store=self.store,
                restore_profiles=("jarvis",),
            )


if __name__ == "__main__":
    unittest.main()
