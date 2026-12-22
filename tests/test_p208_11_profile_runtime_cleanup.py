"""P208.11 runtime catalog and delegated-context cleanup regressions."""
import threading
import unittest
from collections import defaultdict

from core.assistant_dispatch import AssistantDispatcher
from core.assistant_sessions import AssistantSessionRegistry


class ProfileRuntimeCleanupTests(unittest.TestCase):
    def test_session_registry_rejects_profile_removal_while_sessions_remain(self):
        allowed = {"alfred", "custom_one"}
        registry = AssistantSessionRegistry(profile_exists=lambda value: value in allowed)
        session = registry.create("custom_one")
        with self.assertRaisesRegex(RuntimeError, "still own live sessions"):
            registry.refresh_profile_catalog({"alfred"})
        self.assertTrue(registry.delete(session.session_id, profile_id="custom_one"))
        registry.refresh_profile_catalog({"alfred"})
        with self.assertRaises(KeyError):
            registry.create("custom_one")

    def test_dispatcher_can_forget_removed_profile_context_without_registry_lookup(self):
        dispatcher = AssistantDispatcher.__new__(AssistantDispatcher)
        dispatcher._histories = defaultdict(list)
        dispatcher._locks = defaultdict(threading.RLock)
        dispatcher._histories["custom_one"].extend((
            {"role": "user", "content": "private task"},
            {"role": "assistant", "content": "private result"},
        ))
        self.assertTrue(dispatcher.forget_profile_context("custom_one"))
        self.assertNotIn("custom_one", dispatcher._histories)
        self.assertNotIn("custom_one", dispatcher._locks)
        self.assertFalse(dispatcher.forget_profile_context("custom_one"))


if __name__ == "__main__":
    unittest.main()
