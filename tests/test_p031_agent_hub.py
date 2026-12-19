import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths
from core.assistant_profiles import initialize_profiles
from core.agent_hub import AgentHub, AgentEnvelope, MAX_PAYLOAD_BYTES


class AgentHubTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(root)}).start()
        initialize_profiles()
        self.hub = AgentHub()
        self.received = []
        self.hub.register("edith", lambda envelope: self.received.append(envelope) or "accepted")

    def test_message_routes_through_fresh_consent_scope(self):
        captured = {}
        def consent(**kwargs):
            captured.update(kwargs)
            return "approval_pending"
        with patch("core.agent_hub.permissions.request_share", side_effect=consent) as gate:
            status = self.hub.transfer(
                "jarvis", "edith", "message", {"text": "hello"},
                "Send a message", "Send this exact message to EDITH")
        self.assertEqual(status, "approval_pending")
        gate.assert_called_once()
        self.assertEqual(captured["sender_profile_id"], "jarvis")
        self.assertEqual(captured["recipient_profile_id"], "edith")
        self.assertEqual(captured["scope"], "conversation_context")
        self.assertEqual(self.received, [])
        self.assertEqual(captured["run"](), "accepted")
        self.assertEqual(self.received[0], AgentEnvelope(
            "jarvis", "edith", "message", {"text": "hello"}))

    def test_each_transfer_kind_maps_to_narrow_scope(self):
        expected = {
            "message": "conversation_context",
            "task": "tasks",
            "memory": "memory",
            "file": "files",
        }
        for kind, scope in expected.items():
            captured = {}
            with patch("core.agent_hub.permissions.request_share",
                       side_effect=lambda **kw: captured.update(kw) or "pending"):
                self.hub.transfer("jarvis", "edith", kind, {"item": kind},
                                  "Share item", "Exact item description")
            self.assertEqual(captured["scope"], scope)

    def test_unavailable_recipient_fails_closed(self):
        cancelled = []
        status = self.hub.transfer("jarvis", "friday", "task", {"task": "x"},
                                   "Delegate task", "Task details",
                                   on_cancel=lambda: cancelled.append(True))
        self.assertEqual(status, "recipient_unavailable")
        self.assertEqual(cancelled, [True])

    def test_unregister_before_approval_prevents_delivery(self):
        captured = {}
        with patch("core.agent_hub.permissions.request_share",
                   side_effect=lambda **kw: captured.update(kw) or "approval_pending"):
            self.hub.transfer("jarvis", "edith", "task", {"task": "x"},
                              "Delegate task", "Task details")
        self.hub.unregister("edith")
        with self.assertRaisesRegex(RuntimeError, "no longer available"):
            captured["run"]()
        self.assertEqual(self.received, [])

    def test_payload_must_be_json_safe_and_bounded(self):
        with patch("core.agent_hub.permissions.request_share") as gate:
            with self.assertRaises(ValueError):
                self.hub.transfer("jarvis", "edith", "message", {"bad": object()},
                                  "Send", "Details")
            with self.assertRaises(ValueError):
                self.hub.transfer("jarvis", "edith", "message",
                                  {"body": "x" * (MAX_PAYLOAD_BYTES + 1)},
                                  "Send", "Details")
            with self.assertRaises(ValueError):
                self.hub.transfer("jarvis", "edith", "device_access", {},
                                  "Send", "Details")
            gate.assert_not_called()

    def test_payload_is_snapshotted_before_consent(self):
        original = {"items": ["first"]}
        captured = {}
        with patch("core.agent_hub.permissions.request_share",
                   side_effect=lambda **kw: captured.update(kw) or "approval_pending"):
            self.hub.transfer("jarvis", "edith", "message", original,
                              "Send", "Exact payload")
        original["items"].append("later")
        captured["run"]()
        self.assertEqual(self.received[0].payload, {"items": ["first"]})


if __name__ == "__main__":
    unittest.main()
