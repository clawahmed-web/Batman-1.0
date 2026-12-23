"""P208/P208.1: explicit local session persistence and strict input validation."""
import json
import tempfile
from dataclasses import replace
import unittest
from pathlib import Path

from core.assistant_sessions import AssistantSessionRegistry, SessionMessage
from core.assistant_session_store import AssistantSessionStore


class AssistantSessionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.registry = AssistantSessionRegistry(
            lambda profile: profile in {"jarvis", "edith"},
            max_sessions=8,
            max_messages_per_session=10,
        )
        self.store = AssistantSessionStore(
            Path(self.temp.name) / "private" / "sessions"
        )

    def _saved_payload(self):
        session = self.registry.create("jarvis")
        path = self.store.save("jarvis", [session])
        return path, json.loads(path.read_text(encoding="utf-8"))

    def test_round_trip_preserves_messages_metadata_and_pin(self):
        session = self.registry.create("jarvis", title="Research")
        self.registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        self.registry.set_pinned(session.session_id, profile_id="jarvis", pinned=True)
        expected = self.registry.get(session.session_id, profile_id="jarvis")
        self.store.save("jarvis", self.registry.list_sessions(profile_id="jarvis"))
        self.assertEqual(self.store.load("jarvis"), (expected,))
        self.assertEqual(self.store.load("edith"), ())

    def test_no_write_occurs_until_explicit_save(self):
        self.assertEqual(self.store.load("jarvis"), ())
        self.assertFalse(Path(self.temp.name, "private").exists())

    def test_profile_files_are_isolated_and_foreign_rows_rejected(self):
        jarvis = self.registry.create("jarvis")
        edith = self.registry.create("edith")
        self.store.save("jarvis", [jarvis])
        self.store.save("edith", [edith])
        self.assertEqual(self.store.load("jarvis")[0].profile_id, "jarvis")
        self.assertEqual(self.store.load("edith")[0].profile_id, "edith")
        with self.assertRaises(ValueError):
            self.store.save("jarvis", [edith])

    def test_bad_schema_and_role_tampering_are_rejected(self):
        path, payload = self._saved_payload()
        payload["schema_version"] = 99
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")
        payload["schema_version"] = 1
        payload["sessions"][0]["messages"] = [
            {"role": "system", "content": "bad", "created_at": 1}
        ]
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")

    def test_boolean_schema_version_is_not_integer_version_one(self):
        path, payload = self._saved_payload()
        payload["schema_version"] = True
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")

    def test_unhashable_role_values_are_rejected_as_validation_errors(self):
        for invalid_role in ([], {}, ["user"]):
            path, payload = self._saved_payload()
            payload["sessions"][0]["messages"] = [
                {"role": invalid_role, "content": "bad", "created_at": 1}
            ]
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValueError):
                self.store.load("jarvis")

    def test_nonfinite_and_unrepresentably_large_timestamps_are_rejected(self):
        path, payload = self._saved_payload()
        payload["sessions"][0]["created_at"] = float("nan")
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")
        payload["sessions"][0]["created_at"] = 10**400
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")

    def test_duplicate_session_ids_are_rejected(self):
        path, payload = self._saved_payload()
        payload["sessions"].append(dict(payload["sessions"][0]))
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")
        with self.assertRaises(ValueError):
            self.store.save("jarvis", [self.registry.create("jarvis")] * 2)

    def test_save_rejects_malformed_session_ids_and_message_values(self):
        session = self.registry.create("jarvis")
        with self.assertRaises(ValueError):
            self.store.save("jarvis", [replace(session, session_id=" padded ")])
        with self.assertRaises(ValueError):
            self.store.save("jarvis", [replace(session, messages=None)])
        with self.assertRaises(ValueError):
            self.store.save(
                "jarvis",
                [replace(session, messages=(SessionMessage([], "bad", 1),))],
            )

    def test_oversized_snapshot_is_rejected(self):
        path, _ = self._saved_payload()
        path.write_text(" " * (16 * 1024 * 1024 + 1), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")

    def test_delete_only_removes_selected_profile(self):
        jarvis = self.registry.create("jarvis")
        edith = self.registry.create("edith")
        self.store.save("jarvis", [jarvis])
        self.store.save("edith", [edith])
        self.assertTrue(self.store.delete("jarvis"))
        self.assertFalse(self.store.delete("jarvis"))
        self.assertEqual(self.store.load("edith")[0].profile_id, "edith")


if __name__ == "__main__":
    unittest.main()
