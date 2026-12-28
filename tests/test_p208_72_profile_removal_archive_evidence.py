"""P208.72 archive evidence checks for interrupted profile removals."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.assistant_sessions import AssistantSessionRegistry
from core.conversation_archive import ConversationArchiveStore
from core.profile_removal_status import list_pending_profile_removals


class FakeArchiveStore:
    def __init__(self, records):
        self.records = records
        self.requested_profile_id = None

    def list_archives(self, profile_id=None):
        self.requested_profile_id = profile_id
        return tuple(self.records)


class ProfileRemovalArchiveEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-72-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.profiles = self.config / "batman_profiles.json"
        self.profiles.write_text("{}", encoding="utf-8")
        self.avatars = self.config / "avatars" / "models"
        self.avatars.mkdir(parents=True)
        self.journal = self.config / ".profile-removal-custom.json"
        self.archive_root = self.config / "deleted_archive"
        self.archive = ConversationArchiveStore(self.archive_root)
        self.registry = AssistantSessionRegistry(
            lambda profile_id: profile_id == "custom",
            max_sessions=8,
            max_messages_per_session=20,
        )
        self.session = self.registry.create("custom", title="Retained conversation")
        self.session = self.registry.append_exchange(
            self.session.session_id,
            "custom",
            "Question",
            "Answer retained in archive.",
        )

    def write_journal(self, session_ids):
        record = {
            "schema_version": 1,
            "profile_id": "custom",
            "display_name": "Custom Assistant",
            "state": "registry_removed_cleanup_pending",
            "archived_session_ids": list(session_ids),
            "avatar_quarantine": None,
        }
        self.journal.write_text(json.dumps(record), encoding="utf-8")

    def scan(self, archive_store=None):
        return list_pending_profile_removals(
            self.profiles, self.avatars, (), archive_store=archive_store
        )["items"][0]

    @staticmethod
    def archive_record(session):
        return SimpleNamespace(session=session)

    def test_uninitialized_archive_store_is_not_reported_as_empty(self):
        self.write_journal([self.session.session_id])
        item = self.scan()
        self.assertEqual(item["archive_evidence_status"], "not_initialized")
        self.assertIsNone(item["archive_verified_count"])
        self.assertIsNone(item["archive_missing_count"])
        self.assertIsNone(item["archive_ambiguous_count"])

    def test_real_profile_scoped_archive_is_matched_by_schema_and_identity(self):
        self.archive.archive(self.session, assistant_name="Custom Assistant")
        self.write_journal([self.session.session_id])
        item = self.scan(self.archive)
        self.assertEqual(item["archive_evidence_status"], "verified")
        self.assertEqual(item["archive_verified_count"], 1)
        self.assertEqual(item["archive_missing_count"], 0)
        self.assertEqual(item["archive_ambiguous_count"], 0)
        self.assertEqual(item["review_status"], "committed_cleanup_review")
        self.assertEqual(item["journal_review_status"], "committed_cleanup_review")

    def test_missing_archive_is_reported_without_claiming_verification(self):
        self.write_journal([self.session.session_id])
        item = self.scan(self.archive)
        self.assertEqual(item["archive_evidence_status"], "partial")
        self.assertEqual(item["archive_verified_count"], 0)
        self.assertEqual(item["archive_missing_count"], 1)
        self.assertEqual(item["archive_ambiguous_count"], 0)
        self.assertEqual(item["review_status"], "archive_evidence_incomplete")
        self.assertEqual(item["journal_review_status"], "committed_cleanup_review")

    def test_duplicate_archive_identity_is_ambiguous(self):
        self.write_journal([self.session.session_id])
        record = self.archive_record(self.session)
        store = FakeArchiveStore([record, record])
        item = self.scan(store)
        self.assertEqual(store.requested_profile_id, "custom")
        self.assertEqual(item["archive_evidence_status"], "ambiguous")
        self.assertEqual(item["archive_verified_count"], 0)
        self.assertEqual(item["archive_missing_count"], 0)
        self.assertEqual(item["archive_ambiguous_count"], 1)
        self.assertEqual(item["review_status"], "archive_evidence_ambiguous")

    def test_foreign_profile_record_is_never_counted_as_owned_evidence(self):
        self.write_journal([self.session.session_id])
        foreign = SimpleNamespace(
            session=SimpleNamespace(
                session_id=self.session.session_id,
                profile_id="another-assistant",
            )
        )
        store = FakeArchiveStore([foreign])
        item = self.scan(store)
        self.assertEqual(store.requested_profile_id, "custom")
        self.assertEqual(item["archive_evidence_status"], "ambiguous")
        self.assertEqual(item["archive_verified_count"], 0)
        self.assertEqual(item["archive_missing_count"], 0)
        self.assertEqual(item["archive_ambiguous_count"], 1)
        self.assertEqual(item["review_status"], "archive_evidence_ambiguous")

    def test_tampered_archive_is_unreadable_not_misreported_as_missing(self):
        archived = self.archive.archive(self.session, assistant_name="Custom Assistant")
        archived.path.write_text("{tampered", encoding="utf-8")
        self.write_journal([self.session.session_id])
        item = self.scan(self.archive)
        self.assertEqual(item["archive_evidence_status"], "unreadable")
        self.assertEqual(item["archive_evidence_problem"], "ValueError")
        self.assertIsNone(item["archive_verified_count"])
        self.assertIsNone(item["archive_missing_count"])
        self.assertIsNone(item["archive_ambiguous_count"])
        self.assertEqual(item["review_status"], "archive_evidence_unreadable")


if __name__ == "__main__":
    unittest.main()
