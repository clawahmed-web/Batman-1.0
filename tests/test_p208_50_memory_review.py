"""P208.50: strict review snapshots and explicit, conflict-safe memory deletion."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from memory import memory_manager as mm


class MemoryReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "long_term.json"

    def use_path(self):
        return patch.object(mm, "_profile_memory_path", return_value=self.path), patch.object(
            mm, "memory_path_for_profile_readonly", return_value=self.path
        )

    def test_snapshot_includes_all_categories_and_every_session(self):
        original = {
            "identity": {"name": {"value": "Bruce", "updated": "2026-01-01"}},
            "projects": {"batman": {"value": "In progress"}},
            "sessions": [{"date": "2026-01-01", "summary": "First"}, {"date": "2026-01-02", "summary": "Second"}],
        }
        self.path.write_text(json.dumps(original), encoding="utf-8")
        p1, p2 = self.use_path()
        with p1, p2:
            snapshot = mm.memory_review_snapshot("jarvis")
        self.assertEqual(len(snapshot["facts"]), 2)
        self.assertEqual([row["summary"] for row in snapshot["sessions"]], ["First", "Second"])
        self.assertEqual(json.loads(self.path.read_text()), original)

    def test_unreadable_profile_registry_blocks_review(self):
        with patch.object(mm, "memory_path_for_profile_readonly", side_effect=ValueError("bad registry")):
            with self.assertRaises(mm.MemoryReviewError):
                mm.memory_review_snapshot("jarvis")

    def test_missing_store_is_empty_without_creating_file(self):
        p1, p2 = self.use_path()
        with p1, p2:
            snapshot = mm.memory_review_snapshot("jarvis")
        self.assertEqual(snapshot["facts"], [])
        self.assertEqual(snapshot["sessions"], [])
        self.assertFalse(self.path.exists())

    def test_corrupt_json_fails_closed(self):
        self.path.write_text("{broken", encoding="utf-8")
        p1, p2 = self.use_path()
        with p1, p2, self.assertRaises(mm.MemoryReviewError):
            mm.memory_review_snapshot("jarvis")
        self.assertEqual(self.path.read_text(), "{broken")

    def test_non_object_root_fails_closed(self):
        self.path.write_text("[]", encoding="utf-8")
        p1, p2 = self.use_path()
        with p1, p2, self.assertRaises(mm.MemoryReviewError):
            mm.memory_review_snapshot("jarvis")

    def test_malformed_category_fails_closed(self):
        self.path.write_text('{"identity": null}', encoding="utf-8")
        p1, p2 = self.use_path()
        with p1, p2, self.assertRaises(mm.MemoryReviewError):
            mm.memory_review_snapshot("jarvis")

    def test_malformed_sessions_fails_closed(self):
        self.path.write_text('{"identity": {}, "sessions": null}', encoding="utf-8")
        p1, p2 = self.use_path()
        with p1, p2, self.assertRaises(mm.MemoryReviewError):
            mm.memory_review_snapshot("jarvis")

    def test_delete_fact_only_when_fingerprint_matches(self):
        original = {"identity": {"name": {"value": "Bruce"}}, "notes": {"keep": {"value": "safe"}}}
        self.path.write_text(json.dumps(original), encoding="utf-8")
        fingerprint = json.dumps(original["identity"]["name"], ensure_ascii=False, sort_keys=True)
        p1, _ = self.use_path()
        with p1:
            deleted = mm.delete_reviewed_memory_fact("jarvis", "identity", "name", fingerprint)
        saved = json.loads(self.path.read_text())
        self.assertTrue(deleted)
        self.assertNotIn("name", saved["identity"])
        self.assertIn("keep", saved["notes"])

    def test_fact_deletion_is_scoped_to_selected_profile(self):
        alfred_path = Path(self.temp.name) / "alfred.json"
        jarvis_path = Path(self.temp.name) / "jarvis.json"
        alfred = {"identity": {"name": {"value": "Alfred"}}}
        jarvis = {"identity": {"name": {"value": "Bruce"}}}
        alfred_path.write_text(json.dumps(alfred), encoding="utf-8")
        jarvis_path.write_text(json.dumps(jarvis), encoding="utf-8")
        fingerprint = json.dumps(jarvis["identity"]["name"], ensure_ascii=False, sort_keys=True)
        with patch.object(mm, "_profile_memory_path", side_effect=lambda profile: alfred_path if profile == "alfred" else jarvis_path):
            self.assertTrue(mm.delete_reviewed_memory_fact("jarvis", "identity", "name", fingerprint))
        self.assertEqual(json.loads(alfred_path.read_text()), alfred)
        self.assertEqual(json.loads(jarvis_path.read_text())["identity"], {})

    def test_changed_fact_is_not_deleted(self):
        original = {"identity": {"name": {"value": "New value"}}}
        self.path.write_text(json.dumps(original), encoding="utf-8")
        p1, _ = self.use_path()
        with p1, self.assertRaises(mm.MemoryReviewError):
            mm.delete_reviewed_memory_fact("jarvis", "identity", "name", '{"value": "Old value"}')
        self.assertEqual(json.loads(self.path.read_text()), original)

    def test_delete_session_summary_preserves_other_history(self):
        original = {"identity": {}, "sessions": [{"summary": "one"}, {"summary": "two"}]}
        self.path.write_text(json.dumps(original), encoding="utf-8")
        fingerprint = json.dumps(original["sessions"][0], ensure_ascii=False, sort_keys=True)
        p1, _ = self.use_path()
        with p1:
            deleted = mm.delete_reviewed_session_summary("jarvis", 0, fingerprint)
        saved = json.loads(self.path.read_text())
        self.assertTrue(deleted)
        self.assertEqual(saved["sessions"], [{"summary": "two"}])

    def test_stale_session_index_is_not_deleted(self):
        original = {"sessions": [{"summary": "changed"}]}
        self.path.write_text(json.dumps(original), encoding="utf-8")
        p1, _ = self.use_path()
        with p1, self.assertRaises(mm.MemoryReviewError):
            mm.delete_reviewed_session_summary("jarvis", 0, '{"summary": "old"}')
        self.assertEqual(json.loads(self.path.read_text()), original)


if __name__ == "__main__":
    unittest.main()
