"""P208.48: memory capacity refuses writes without deleting existing facts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from memory import memory_manager


class MemoryRetentionTests(unittest.TestCase):
    def setUp(self):
        self._max_chars = memory_manager.MEMORY_MAX_CHARS

    def tearDown(self):
        memory_manager.MEMORY_MAX_CHARS = self._max_chars

    def test_oversized_save_refuses_without_mutating_input_or_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            original = b'{"notes":{"keep":{"value":"existing fact"}}}'
            target.write_bytes(original)
            candidate = {"notes": {"new_fact": {"value": "new data"}}}
            before = json.loads(json.dumps(candidate))
            memory_manager.MEMORY_MAX_CHARS = 8

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                with self.assertRaises(memory_manager.MemoryCapacityError) as caught:
                    memory_manager.save_memory(candidate)

            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(candidate, before)
            self.assertGreater(caught.exception.attempted_chars, 8)
            self.assertEqual(caught.exception.max_chars, 8)
            self.assertIn("No existing memory was deleted or overwritten", str(caught.exception))

    def test_update_memory_keeps_previous_disk_state_when_capacity_is_exceeded(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            original = json.dumps({
                "identity": {},
                "preferences": {},
                "projects": {},
                "relationships": {},
                "wishes": {},
                "notes": {"important": {"value": "keep this fact", "updated": "2026-12-23"}},
            }, ensure_ascii=False).encode("utf-8")
            target.write_bytes(original)
            memory_manager.MEMORY_MAX_CHARS = 20

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                with self.assertRaises(memory_manager.MemoryCapacityError):
                    memory_manager.update_memory({"notes": {"new_fact": {"value": "another important fact"}}})

            self.assertEqual(target.read_bytes(), original)
            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                loaded = memory_manager.load_memory()
            self.assertEqual(loaded["notes"]["important"]["value"], "keep this fact")
            self.assertNotIn("new_fact", loaded["notes"])

    def test_write_at_exact_capacity_is_allowed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            payload = {"notes": {"fact": {"value": "kept"}}}
            exact_size = len(json.dumps(payload, ensure_ascii=False))
            memory_manager.MEMORY_MAX_CHARS = exact_size

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                memory_manager.save_memory(payload)

            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), payload)

    def test_long_memory_fact_is_preserved_without_silent_truncation(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            value = "x" * 700
            memory_manager.MEMORY_MAX_CHARS = 10_000

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                memory_manager.update_memory({"notes": {"long_fact": {"value": value}}})
                loaded = memory_manager.load_memory()

            self.assertEqual(loaded["notes"]["long_fact"]["value"], value)

    def test_session_summaries_are_not_automatically_pruned_to_three(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            memory_manager.MEMORY_MAX_CHARS = 10_000

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                for index in range(4):
                    memory_manager.save_session_summary(f"summary {index}")
                loaded = memory_manager.load_memory()

            self.assertEqual([row["summary"] for row in loaded["sessions"]],
                             [f"summary {index}" for index in range(4)])

    def test_long_session_summary_is_preserved_without_silent_truncation(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            summary = "s" * 600
            memory_manager.MEMORY_MAX_CHARS = 10_000

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                memory_manager.save_session_summary(summary)
                loaded = memory_manager.load_memory()

            self.assertEqual(loaded["sessions"][0]["summary"], summary)

    def test_session_summary_capacity_refusal_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            original = json.dumps({"sessions": [{"date": "2026-12-22", "summary": "keep"}]}).encode()
            target.write_bytes(original)
            memory_manager.MEMORY_MAX_CHARS = 10

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                with self.assertRaises(memory_manager.MemoryCapacityError):
                    memory_manager.save_session_summary("new summary")

            self.assertEqual(target.read_bytes(), original)

    def test_update_refuses_to_overwrite_corrupt_existing_memory(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            original = b'{"notes": {"unfinished": '
            target.write_bytes(original)

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                with self.assertRaises(memory_manager.MemoryStoreReadError):
                    memory_manager.update_memory({"notes": {"new_fact": {"value": "must not replace"}}})

            self.assertEqual(target.read_bytes(), original)

    def test_save_refuses_non_object_existing_memory_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            original = b"[]"
            target.write_bytes(original)

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                with self.assertRaises(memory_manager.MemoryStoreReadError):
                    memory_manager.save_memory({"notes": {"new_fact": {"value": "must not replace"}}})

            self.assertEqual(target.read_bytes(), original)

    def test_update_refuses_malformed_existing_category_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "long_term.json"
            original = b'{"notes": ["legacy data that must be reviewed"]}'
            target.write_bytes(original)

            with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                with self.assertRaises(memory_manager.MemoryStoreReadError):
                    memory_manager.update_memory({"notes": {"new_fact": {"value": "must not replace"}}})

            self.assertEqual(target.read_bytes(), original)

    def test_save_refuses_null_category_and_session_history(self):
        for original in (b'{"notes": null}', b'{"sessions": null}'):
            with self.subTest(original=original), tempfile.TemporaryDirectory() as temp:
                target = Path(temp) / "long_term.json"
                target.write_bytes(original)

                with patch.object(memory_manager, "_profile_memory_path", return_value=target):
                    with self.assertRaises(memory_manager.MemoryStoreReadError):
                        memory_manager.save_memory({"notes": {"new_fact": {"value": "must not replace"}}})

                self.assertEqual(target.read_bytes(), original)

    def test_capacity_error_exposes_actionable_non_destructive_message(self):
        error = memory_manager.MemoryCapacityError(250, 100)
        self.assertIn("250", str(error))
        self.assertIn("100", str(error))
        self.assertIn("assistant memory viewer", str(error))

    def test_main_reports_capacity_refusal_instead_of_acknowledging_success(self):
        source = (APP / "main.py").read_text(encoding="utf-8")
        self.assertIn("except MemoryWriteRejected as exc:", source)
        self.assertIn('"result": "not_saved"', source)
        self.assertIn("self.ui.write_log(message)", source)
        self.assertNotIn("set_trim_notifier", source)
        self.assertIn("self._session_log = log + self._session_log", source)
        self.assertIn("Session summary was not saved", source)


if __name__ == "__main__":
    unittest.main()
