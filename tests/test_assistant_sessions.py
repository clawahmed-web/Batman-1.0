"""P200: independent interactive sessions stay isolated by assistant profile."""
import threading
import unittest

from core.assistant_sessions import AssistantSessionRegistry


class AssistantSessionRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = AssistantSessionRegistry(
            lambda profile_id: profile_id in {"jarvis", "edith"},
            max_sessions=8,
            max_messages_per_session=4,
        )

    def test_sessions_keep_separate_histories_for_the_same_assistant(self):
        first = self.registry.create("jarvis", title="Work")
        second = self.registry.create("jarvis", title="Research")
        self.registry.append_message(first.session_id, "jarvis", "user", "First topic")
        self.registry.append_message(second.session_id, "jarvis", "user", "Second topic")
        self.assertEqual(
            [message.content for message in self.registry.get(first.session_id, profile_id="jarvis").messages],
            ["First topic"],
        )
        self.assertEqual(
            [message.content for message in self.registry.get(second.session_id, profile_id="jarvis").messages],
            ["Second topic"],
        )

    def test_different_assistants_cannot_read_or_write_each_others_sessions(self):
        session = self.registry.create("jarvis")
        with self.assertRaises(KeyError):
            self.registry.get(session.session_id, profile_id="edith")
        with self.assertRaises(KeyError):
            self.registry.append_message(session.session_id, "edith", "user", "cross-profile")
        self.assertFalse(self.registry.delete(session.session_id, profile_id="edith"))
        self.assertEqual(self.registry.get(session.session_id, profile_id="jarvis").profile_id, "jarvis")

    def test_system_and_tool_roles_are_rejected(self):
        session = self.registry.create("jarvis")
        for role in ("system", "tool", "developer", ""):
            with self.subTest(role=role):
                with self.assertRaises(ValueError):
                    self.registry.append_message(session.session_id, "jarvis", role, "not allowed")

    def test_closed_session_is_readable_but_cannot_accept_more_messages(self):
        session = self.registry.create("jarvis")
        self.registry.append_message(session.session_id, "jarvis", "user", "hello")
        closed = self.registry.close(session.session_id, profile_id="jarvis")
        self.assertIsNotNone(closed.closed_at)
        self.assertEqual(len(self.registry.get(session.session_id, profile_id="jarvis").messages), 1)
        with self.assertRaises(RuntimeError):
            self.registry.append_message(session.session_id, "jarvis", "assistant", "reply")
        self.assertEqual(self.registry.close(session.session_id, profile_id="jarvis"), closed)

    def test_session_and_message_limits_are_enforced_without_silent_eviction(self):
        first = self.registry.create("jarvis")
        for index in range(4):
            self.registry.append_message(first.session_id, "jarvis", "user", f"message {index}")
        with self.assertRaises(RuntimeError):
            self.registry.append_message(first.session_id, "jarvis", "user", "overflow")
        for _ in range(7):
            self.registry.create("edith")
        with self.assertRaises(RuntimeError):
            self.registry.create("jarvis")
        self.assertEqual(len(self.registry.list_sessions(profile_id="jarvis")), 1)
        self.assertEqual(len(self.registry.list_sessions(profile_id="edith")), 7)

    def test_list_is_scoped_and_ordered_by_recent_activity(self):
        jarvis = self.registry.create("jarvis")
        edith = self.registry.create("edith")
        self.registry.append_message(jarvis.session_id, "jarvis", "user", "latest")
        self.assertEqual([s.session_id for s in self.registry.list_sessions(profile_id="jarvis")], [jarvis.session_id])
        self.assertEqual({s.profile_id for s in self.registry.list_sessions(profile_id="edith")}, {"edith"})

    def test_concurrent_sessions_do_not_mix_messages(self):
        registry = AssistantSessionRegistry(lambda profile_id: profile_id in {"jarvis", "edith"}, max_sessions=8, max_messages_per_session=100)
        sessions = [registry.create("jarvis", title=f"Session {i}") for i in range(4)]
        barrier = threading.Barrier(len(sessions))
        failures = []

        def write(session, index):
            try:
                barrier.wait(timeout=3)
                for message_index in range(25):
                    registry.append_message(
                        session.session_id, "jarvis", "user",
                        f"session-{index}-message-{message_index}",
                    )
            except Exception as exc:
                failures.append(exc)

        threads = [
            threading.Thread(target=write, args=(session, index))
            for index, session in enumerate(sessions)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        self.assertEqual(failures, [])
        for index, session in enumerate(sessions):
            contents = [item.content for item in registry.get(session.session_id, profile_id="jarvis").messages]
            self.assertEqual(len(contents), 25)
            self.assertTrue(all(value.startswith(f"session-{index}-") for value in contents))

    def test_rename_is_profile_scoped_and_preserves_history(self):
        session = self.registry.create("jarvis", title="Original")
        self.registry.append_message(session.session_id, "jarvis", "user", "keep this")
        renamed = self.registry.rename(
            session.session_id, profile_id="jarvis", title="Project notes"
        )
        self.assertEqual(renamed.title, "Project notes")
        self.assertEqual([m.content for m in renamed.messages], ["keep this"])
        with self.assertRaises(KeyError):
            self.registry.rename(
                session.session_id, profile_id="edith", title="Cross profile"
            )
        with self.assertRaises(ValueError):
            self.registry.rename(session.session_id, profile_id="jarvis", title=" ")


    def test_pinning_is_profile_scoped_and_pinned_sessions_sort_first(self):
        first = self.registry.create("jarvis", title="Recent")
        second = self.registry.create("jarvis", title="Pinned")
        other = self.registry.create("edith", title="Other profile")
        pinned = self.registry.set_pinned(
            second.session_id, profile_id="jarvis", pinned=True
        )
        self.assertTrue(pinned.pinned)
        self.assertEqual(
            [item.session_id for item in self.registry.list_sessions(profile_id="jarvis")][0],
            second.session_id,
        )
        with self.assertRaises(KeyError):
            self.registry.set_pinned(other.session_id, profile_id="jarvis", pinned=True)
        with self.assertRaises(ValueError):
            self.registry.set_pinned(first.session_id, profile_id="jarvis", pinned=1)
        unpinned = self.registry.set_pinned(
            second.session_id, profile_id="jarvis", pinned=False
        )
        self.assertFalse(unpinned.pinned)
        self.assertTrue(all(not item.pinned for item in self.registry.list_sessions(profile_id="jarvis")))


    def test_capacity_metrics_track_all_profiles_and_release_on_delete(self):
        first = self.registry.create("jarvis")
        self.registry.create("edith")
        self.assertEqual(self.registry.capacity, 8)
        self.assertEqual(self.registry.total_sessions, 2)
        self.registry.delete(first.session_id, profile_id="jarvis")
        self.assertEqual(self.registry.total_sessions, 1)

    def test_clear_history_preserves_session_identity_title_pin_and_profile(self):
        session = self.registry.create("jarvis", title="Keep this title")
        self.registry.append_message(session.session_id, "jarvis", "user", "remove this")
        self.registry.set_pinned(session.session_id, profile_id="jarvis", pinned=True)
        cleared = self.registry.clear_history(session.session_id, profile_id="jarvis")
        self.assertEqual(cleared.session_id, session.session_id)
        self.assertEqual(cleared.profile_id, "jarvis")
        self.assertEqual(cleared.title, "Keep this title")
        self.assertTrue(cleared.pinned)
        self.assertEqual(cleared.messages, ())
        with self.assertRaises(KeyError):
            self.registry.clear_history(session.session_id, profile_id="edith")

    def test_unknown_profiles_and_invalid_limits_are_rejected(self):
        with self.assertRaises(KeyError):
            self.registry.create("not-a-profile")
        with self.assertRaises(ValueError):
            AssistantSessionRegistry(lambda _profile: True, max_sessions=0)
        with self.assertRaises(ValueError):
            AssistantSessionRegistry(lambda _profile: True, max_messages_per_session=1)


if __name__ == "__main__":
    unittest.main()
