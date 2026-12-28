"""P208.5: verified archive copies and explicit restore/delete behavior."""
import tempfile
import unittest
from pathlib import Path

from core.assistant_sessions import AssistantSessionRegistry
from core.conversation_archive import ConversationArchiveStore
from core.storage_quota import StorageQuotaError, StorageQuotaManager


class ConversationArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.archive_root = Path(self.temp.name) / "archive"
        self.registry = AssistantSessionRegistry(
            lambda profile: profile in {"jarvis", "edith"},
            max_sessions=8,
            max_messages_per_session=20,
        )
        self.session = self.registry.create("jarvis", title="Research notes")
        self.session = self.registry.append_exchange(
            self.session.session_id,
            "jarvis",
            "Find the key result",
            "The key result is preserved in the archive.",
        )
        self.archive = ConversationArchiveStore(self.archive_root)

    def test_archive_copy_is_reopened_and_verified_without_deleting_live_session(self):
        archived = self.archive.archive(self.session, assistant_name="Jarvis")
        self.assertEqual(archived.session, self.session)
        self.assertEqual(archived.assistant_name, "Jarvis")
        self.assertTrue(archived.path.is_file())
        self.assertEqual(
            self.registry.get(self.session.session_id, profile_id="jarvis"),
            self.session,
        )


    def test_archive_preserves_assistant_display_name(self):
        archived = self.archive.archive(self.session, assistant_name="Jarvis")
        self.assertEqual(archived.assistant_name, "Jarvis")
        exported = self.archive.to_markdown(archived)
        self.assertIn("- Assistant: Jarvis", exported)


    def test_rearchiving_identical_conversation_is_idempotent(self):
        first = self.archive.archive(self.session, assistant_name="Jarvis")
        second = self.archive.archive(self.session, assistant_name="Jarvis")
        self.assertEqual(first.path, second.path)
        self.assertEqual(first.session, second.session)
        self.assertEqual(first.archived_at, second.archived_at)

    def test_rearchiving_same_id_with_different_content_never_overwrites(self):
        self.archive.archive(self.session, assistant_name="Jarvis")
        changed = self.registry.append_exchange(
            self.session.session_id,
            "jarvis",
            "second question",
            "new response",
        )
        with self.assertRaisesRegex(FileExistsError, "different archive"):
            self.archive.archive(changed, assistant_name="Jarvis")
        stored = self.archive.list_archives("jarvis")[0]
        self.assertEqual(stored.session, self.session)

    def test_archive_duplicate_never_overwrites_existing_copy(self):
        # An identical copy is an idempotent retry on purpose: a previous archive may
        # have succeeded before the live deletion failed. What must never happen is an
        # overwrite, so the bytes and the archive identity are what this checks.
        first = self.archive.archive(self.session)
        original = first.path.read_bytes()
        again = self.archive.archive(self.session)
        self.assertEqual(again.path, first.path)
        self.assertEqual(first.path.read_bytes(), original)

    def test_archive_search_is_profile_scoped_and_searches_transcript(self):
        self.archive.archive(self.session)
        self.assertEqual(len(self.archive.search("key result", "jarvis")), 1)
        self.assertEqual(self.archive.search("key result", "edith"), ())
        self.assertEqual(len(self.archive.search("Research")), 1)

    def test_archive_export_preserves_assistant_and_conversation_identity(self):
        archived = self.archive.archive(self.session, assistant_name="Jarvis")
        markdown = self.archive.to_markdown(archived)
        self.assertIn(self.session.session_id, markdown)
        self.assertIn("Jarvis", markdown)
        self.assertIn("jarvis", markdown)
        self.assertIn("Research notes", markdown)
        self.assertIn("The key result is preserved", markdown)

    def test_archive_permanent_delete_requires_explicit_confirmation(self):
        archived = self.archive.archive(self.session)
        with self.assertRaises(PermissionError):
            self.archive.delete(self.session.session_id, "jarvis")
        self.assertTrue(archived.path.exists())
        self.assertTrue(self.archive.delete(self.session.session_id, "jarvis", confirmed=True))
        self.assertFalse(archived.path.exists())

    def test_archive_restore_preserves_session_identity_and_messages(self):
        self.archive.archive(self.session)
        self.assertTrue(self.registry.delete(self.session.session_id, profile_id="jarvis"))
        restored = self.archive.list_archives("jarvis")[0]
        active = self.registry.restore_archived(restored.session)
        self.assertEqual(active.session_id, self.session.session_id)
        self.assertEqual(active.profile_id, self.session.profile_id)
        self.assertEqual(active.title, self.session.title)
        self.assertEqual(active.messages, self.session.messages)
        self.assertEqual(len(self.archive.list_archives("jarvis")), 1)

    def test_archive_quota_failure_does_not_publish_partial_copy(self):
        manager = StorageQuotaManager(self.archive_root, 1)
        archive = ConversationArchiveStore(self.archive_root, quota_manager=manager)
        with self.assertRaises(StorageQuotaError):
            archive.archive(self.session)
        self.assertEqual(archive.list_archives(), ())



    def test_permanent_delete_refuses_symlinked_profile_directory(self):
        archived = self.archive.archive(self.session)
        profile_folder = archived.path.parent
        moved = profile_folder.with_name(profile_folder.name + "-real")
        profile_folder.rename(moved)
        try:
            profile_folder.symlink_to(moved, target_is_directory=True)
        except (OSError, NotImplementedError):
            moved.rename(profile_folder)
            self.skipTest("Symlink creation is not available")
        with self.assertRaisesRegex(ValueError, "symbolic links"):
            self.archive.delete(self.session.session_id, "jarvis", confirmed=True)
        self.assertTrue((moved / archived.path.name).exists())

    def test_archive_path_must_match_embedded_profile_and_conversation_identity(self):
        archived = self.archive.archive(self.session)
        renamed = archived.path.with_name("different-id.json")
        archived.path.rename(renamed)
        with self.assertRaisesRegex(ValueError, "path does not match"):
            self.archive.list_archives("jarvis")

    def test_archive_root_cannot_traverse_symlinked_parent(self):
        external = Path(self.temp.name) / "external"
        external.mkdir()
        link = Path(self.temp.name) / "linked-parent"
        try:
            link.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        unsafe = ConversationArchiveStore(link / "archive")
        with self.assertRaisesRegex(ValueError, "symbolic links"):
            unsafe.archive(self.session)

    def test_corrupt_archive_is_not_silently_returned(self):
        folder = self.archive_root / self.archive._profile_folder("jarvis")
        folder.mkdir(parents=True)
        corrupt = folder / (self.session.session_id + ".json")
        corrupt.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.archive.list_archives("jarvis")


if __name__ == "__main__":
    unittest.main()
