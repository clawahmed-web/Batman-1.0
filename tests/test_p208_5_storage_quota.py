"""P208.5: library quota accounting and non-destructive inventory."""
import json
import tempfile
import os
import unittest
from pathlib import Path

from core.storage_quota import StorageQuotaError, StorageQuotaManager
from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry
from core.storage_settings import (
    LibraryStorageSettings, LibraryStorageSettingsStore, directory_has_entries
)


class StorageQuotaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "library"
        self.root.mkdir()
        self.manager = StorageQuotaManager(self.root, 100, warning_ratio=0.8)

    def test_empty_library_reports_full_remaining_capacity(self):
        usage = self.manager.snapshot()
        self.assertEqual(usage.used_bytes, 0)
        self.assertEqual(usage.remaining_bytes, 100)
        self.assertFalse(usage.warning)
        self.assertFalse(usage.full)

    def test_inventory_counts_files_and_groups_by_top_level_category(self):
        (self.root / "Conversations").mkdir()
        (self.root / "Archive").mkdir()
        (self.root / "Conversations" / "jarvis.json").write_bytes(b"a" * 30)
        (self.root / "Archive" / "edith.json").write_bytes(b"b" * 15)
        entries = self.manager.inventory()
        self.assertEqual([item.size_bytes for item in entries], [30, 15])
        self.assertEqual(entries[0].category, "Conversations")
        self.assertEqual(entries[1].category, "Archive")

    def test_usage_by_category_supports_storage_review_breakdown(self):
        (self.root / "Conversations").mkdir()
        (self.root / "Archive").mkdir()
        (self.root / "Conversations" / "one.json").write_bytes(b"a" * 12)
        (self.root / "Conversations" / "two.json").write_bytes(b"b" * 8)
        (self.root / "Archive" / "old.json").write_bytes(b"c" * 25)
        self.assertEqual(
            self.manager.usage_by_category(),
            {"Archive": 25, "Conversations": 20},
        )

    def test_warning_and_full_states_follow_user_quota(self):
        (self.root / "large.bin").write_bytes(b"x" * 80)
        usage = self.manager.snapshot()
        self.assertTrue(usage.warning)
        self.assertTrue(usage.full is False)
        self.assertEqual(usage.remaining_bytes, 20)
        self.manager.set_quota(80)
        self.assertTrue(self.manager.snapshot().full)


    def test_warning_threshold_can_be_updated_without_changing_quota(self):
        (self.root / "warning.bin").write_bytes(b"x" * 75)
        self.manager.set_warning_ratio(0.75)
        usage = self.manager.snapshot()
        self.assertTrue(usage.warning)
        self.assertEqual(usage.quota_bytes, 100)

    def test_reservation_rejects_over_quota_without_deleting_data(self):
        original = self.root / "keep.txt"
        original.write_bytes(b"keep")
        with self.assertRaises(StorageQuotaError):
            with self.manager.reserve(97):
                pass
        self.assertEqual(original.read_bytes(), b"keep")
        self.assertEqual(self.manager.snapshot().reserved_bytes, 0)

    def test_reservation_is_visible_and_released_after_success_or_failure(self):
        with self.manager.reserve(60):
            self.assertEqual(self.manager.snapshot().reserved_bytes, 60)
            self.assertEqual(self.manager.snapshot().remaining_bytes, 40)
        self.assertEqual(self.manager.snapshot().reserved_bytes, 0)
        with self.assertRaises(RuntimeError):
            with self.manager.reserve(10):
                raise RuntimeError("simulated write failure")
        self.assertEqual(self.manager.snapshot().reserved_bytes, 0)

    def test_protected_items_are_flagged_but_never_mutated(self):
        item = self.root / "Conversations" / "pinned.json"
        item.parent.mkdir()
        item.write_bytes(b"pinned")
        self.manager.protect("Conversations/pinned.json")
        entry = self.manager.inventory()[0]
        self.assertTrue(entry.protected)
        self.assertTrue(item.exists())
        self.manager.protect("Conversations/pinned.json", False)
        self.assertFalse(self.manager.inventory()[0].protected)



    def test_protecting_a_folder_marks_all_descendant_files(self):
        nested = self.root / "Conversations" / "Jarvis"
        nested.mkdir(parents=True)
        item = nested / "important.json"
        item.write_bytes(b"keep")
        self.manager.protect("Conversations")
        entry = self.manager.inventory()[0]
        self.assertEqual(entry.relative_path, "Conversations/Jarvis/important.json")
        self.assertTrue(entry.protected)

    def test_session_store_blocks_over_quota_writes_and_rolls_back_memory(self):
        store_root = self.root / "Conversations"
        manager = StorageQuotaManager(self.root, 4096)
        store = AssistantSessionStore(store_root, quota_manager=manager)
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Quota test")
        original = store.load("jarvis")
        self.assertEqual(len(original), 1)
        used = manager.snapshot().used_bytes
        manager.set_quota(used + 1)

        with self.assertRaises(RuntimeError):
            registry.append_exchange(
                session.session_id, "jarvis", "This should be blocked", "No write"
            )

        self.assertEqual(registry.get(session.session_id, profile_id="jarvis").messages, ())
        self.assertEqual(store.load("jarvis"), original)
        self.assertEqual(manager.snapshot().remaining_bytes, 1)



    def test_recovery_snapshot_uses_selected_backup_folder_and_restores(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        conversation_quota = StorageQuotaManager(conversation_root, 8192)
        backup_quota = StorageQuotaManager(backup_root, 8192)
        store = AssistantSessionStore(
            conversation_root,
            quota_manager=conversation_quota,
            backup_directory=backup_root,
            backup_quota_manager=backup_quota,
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="External backup")
        original = store.load("jarvis")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        backup_path = store._backup_path("jarvis")
        self.assertTrue(backup_path.is_file())
        self.assertEqual(backup_path.parent, backup_root)
        self.assertFalse(store._path("jarvis").with_suffix(".json.bak").exists())
        store._path("jarvis").write_text("{broken", encoding="utf-8")

        recovered_store = AssistantSessionStore(
            conversation_root,
            quota_manager=conversation_quota,
            backup_directory=backup_root,
            backup_quota_manager=backup_quota,
        )
        self.assertEqual(recovered_store.load("jarvis"), original)
        self.assertIn("jarvis", recovered_store.recovered_profiles)

    def test_separate_backup_quota_blocks_rotation_without_losing_live_snapshot(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        conversation_quota = StorageQuotaManager(conversation_root, 8192)
        backup_quota = StorageQuotaManager(backup_root, 8192)
        store = AssistantSessionStore(
            conversation_root,
            quota_manager=conversation_quota,
            backup_directory=backup_root,
            backup_quota_manager=backup_quota,
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Backup quota")
        before = store.load("jarvis")
        backup_quota.set_quota(1)
        with self.assertRaises(RuntimeError):
            registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        self.assertEqual(registry.get(session.session_id, profile_id="jarvis").messages, ())
        self.assertEqual(store.load("jarvis"), before)
        self.assertFalse(store._backup_path("jarvis").exists())

    def test_profile_tombstone_prevents_recovery_from_separate_backup_folder(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Delete backup")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        self.assertTrue(store._backup_path("jarvis").exists())
        self.assertTrue(store.delete("jarvis"))
        self.assertFalse(store._backup_path("jarvis").exists())
        self.assertEqual(store.load("jarvis"), ())



    def test_session_load_fails_closed_when_backup_root_is_replaced_by_symlink(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        external = self.root.parent / "external-backups"
        external.mkdir()
        backup_manager = StorageQuotaManager(backup_root, 8192)
        store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=backup_manager,
        )
        session_registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=store,
            restore_profiles=("jarvis",),
        )
        session_registry.create("jarvis", title="Symlink backup root")
        import shutil
        shutil.rmtree(backup_root)
        try:
            backup_root.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        with self.assertRaises(OSError):
            store.load("jarvis")

    def test_legacy_backup_migration_copies_verifies_and_retains_source(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        live_quota = StorageQuotaManager(conversation_root, 8192)
        legacy_store = AssistantSessionStore(
            conversation_root, quota_manager=live_quota
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Legacy backup")
        original = legacy_store.load("jarvis")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        legacy_path = legacy_store._backup_path("jarvis")
        self.assertTrue(legacy_path.exists())

        migrated_store = AssistantSessionStore(
            conversation_root,
            quota_manager=live_quota,
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        self.assertEqual(migrated_store.migrate_legacy_backups(), (1, 0))
        self.assertTrue(legacy_path.exists())
        self.assertTrue(migrated_store._backup_path("jarvis").exists())
        self.assertEqual(migrated_store.migrate_legacy_backups(), (0, 0))
        migrated_store._path("jarvis").write_text("{broken", encoding="utf-8")
        self.assertEqual(migrated_store.load("jarvis"), original)

    def test_legacy_backup_migration_respects_backup_quota_and_keeps_source(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        legacy_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Legacy quota")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        legacy_path = legacy_store._backup_path("jarvis")
        migrated_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 1),
        )
        with self.assertRaises(StorageQuotaError):
            migrated_store.migrate_legacy_backups()
        self.assertTrue(legacy_path.exists())
        self.assertFalse(migrated_store._backup_path("jarvis").exists())


    def test_legacy_backup_conflict_does_not_block_other_profile_migration(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        live_quota = StorageQuotaManager(conversation_root, 16384)
        legacy_store = AssistantSessionStore(
            conversation_root, quota_manager=live_quota
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile in {"jarvis", "edith"},
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis", "edith"),
        )
        for profile in ("jarvis", "edith"):
            session = registry.create(profile, title="Legacy " + profile)
            registry.append_exchange(
                session.session_id, profile, "Question", "Answer"
            )

        sources = sorted(conversation_root.glob("assistant-sessions-*.json.bak"))
        self.assertEqual(len(sources), 2)
        first_raw = json.loads(sources[0].read_text(encoding="utf-8"))
        conflicting_profile = first_raw["profile_id"]
        migrated_store = AssistantSessionStore(
            conversation_root,
            quota_manager=live_quota,
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 16384),
        )
        conflict_path = migrated_store._backup_path(conflicting_profile)
        conflict_path.parent.mkdir(parents=True, exist_ok=True)
        conflict_path.write_bytes(b"existing different backup")

        self.assertEqual(migrated_store.migrate_legacy_backups(), (1, 1))
        self.assertTrue(sources[0].exists())
        self.assertTrue(sources[1].exists())
        other_profile = next(
            profile for profile in ("jarvis", "edith")
            if profile != conflicting_profile
        )
        self.assertTrue(migrated_store._backup_path(other_profile).exists())
        self.assertEqual(conflict_path.read_bytes(), b"existing different backup")



    def test_atomic_new_backup_publication_never_replaces_existing_file(self):
        destination = self.root / "RecoveryBackups" / "snapshot.json.bak"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"original")
        self.assertFalse(
            AssistantSessionStore._atomic_write_new(destination, b"replacement")
        )
        self.assertEqual(destination.read_bytes(), b"original")
        fresh = destination.with_name("fresh.json.bak")
        self.assertTrue(AssistantSessionStore._atomic_write_new(fresh, b"new"))
        self.assertEqual(fresh.read_bytes(), b"new")

    def test_legacy_backup_migration_never_overwrites_a_different_valid_backup(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        legacy_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Legacy conflict")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        legacy_path = legacy_store._backup_path("jarvis")
        destination_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        destination = destination_store._backup_path("jarvis")
        destination.parent.mkdir(parents=True, exist_ok=True)
        legacy_before = legacy_path.read_bytes()
        conflicting = legacy_before.replace(b"Legacy conflict", b"Newer conflict")
        destination.write_bytes(conflicting)
        self.assertEqual(destination_store.migrate_legacy_backups(), (0, 0))
        self.assertEqual(legacy_path.read_bytes(), legacy_before)
        self.assertEqual(destination.read_bytes(), conflicting)

    def test_legacy_backup_migration_skips_deleted_profiles(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        legacy_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Deleted legacy")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        legacy_path = legacy_store._backup_path("jarvis")
        migrated_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        migrated_store._atomic_write(migrated_store._deleted_path("jarvis"), b"deleted")
        self.assertEqual(migrated_store.migrate_legacy_backups(), (0, 1))
        self.assertFalse(legacy_path.exists())
        self.assertFalse(migrated_store._path("jarvis").exists())
        self.assertFalse(migrated_store._backup_path("jarvis").exists())
        self.assertEqual(migrated_store.load("jarvis"), ())

    def test_delete_with_external_backup_root_removes_legacy_backup_copy(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        legacy_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Delete legacy copy")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        legacy_backup = legacy_store._backup_path("jarvis")
        external_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        self.assertEqual(external_store.migrate_legacy_backups(), (1, 0))
        self.assertTrue(legacy_backup.exists())
        self.assertTrue(external_store.delete("jarvis"))
        self.assertFalse(legacy_backup.exists())
        self.assertFalse(external_store._path("jarvis").exists())
        self.assertFalse(external_store._backup_path("jarvis").exists())
        self.assertEqual(external_store.load("jarvis"), ())

    def test_clear_history_removes_legacy_backup_copy_after_new_snapshots_commit(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        legacy_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
        )
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis", title="Clear legacy copy")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        legacy_backup = legacy_store._backup_path("jarvis")
        self.assertTrue(legacy_backup.exists())
        external_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        external_store.save("jarvis", (), preserve_backup=False)
        self.assertFalse(legacy_backup.exists())
        self.assertFalse(external_store._clearing_path("jarvis").exists())
        self.assertEqual(external_store.load("jarvis"), ())


    def test_explicit_reactivation_removes_legacy_backup_before_new_save(self):
        conversation_root = self.root / "Conversations"
        backup_root = self.root.parent / "RecoveryBackups"
        legacy_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
        )
        legacy_registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=legacy_store,
            restore_profiles=("jarvis",),
        )
        old_session = legacy_registry.create("jarvis", title="Old deleted history")
        legacy_registry.append_exchange(old_session.session_id, "jarvis", "Old", "Transcript")
        legacy_backup = legacy_store._backup_path("jarvis")
        external_store = AssistantSessionStore(
            conversation_root,
            quota_manager=StorageQuotaManager(conversation_root, 8192),
            backup_directory=backup_root,
            backup_quota_manager=StorageQuotaManager(backup_root, 8192),
        )
        external_store._atomic_write(external_store._deleted_path("jarvis"), b"deleted")
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            max_sessions=8,
            max_messages_per_session=20,
            store=external_store,
            restore_profiles=("jarvis",),
        )
        new_session = registry.create("jarvis", title="Fresh conversation")
        self.assertFalse(legacy_backup.exists())
        self.assertNotEqual(new_session.session_id, old_session.session_id)
        self.assertEqual(
            [item.title for item in external_store.load("jarvis")],
            ["Fresh conversation"],
        )

    def test_reserved_bytes_are_included_in_warning_ratio(self):
        with self.manager.reserve(85):
            usage = self.manager.snapshot()
            self.assertTrue(usage.warning)
            self.assertEqual(usage.remaining_bytes, 15)
            self.assertFalse(usage.full)
        self.assertEqual(self.manager.snapshot().remaining_bytes, 100)

    def test_symlinked_file_is_counted_without_following_target(self):
        target = Path(self.temp.name) / "outside-secret.bin"
        target.write_bytes(b"x" * 37)
        link = self.root / "external-link"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        entries = self.manager.inventory()
        self.assertEqual(len(entries), 1)
        self.assertTrue(entries[0].symbolic_link)
        # A symbolic link's own size is the target path length on POSIX and 0 on
        # Windows; either way it must be the link's size, never the target's content.
        self.assertEqual(entries[0].size_bytes, os.lstat(link).st_size)
        self.assertNotEqual(entries[0].size_bytes, target.stat().st_size)
        self.assertEqual(self.manager.snapshot().used_bytes, entries[0].size_bytes)
        self.assertEqual(target.read_bytes(), b"x" * 37)

    def test_symlinked_directory_is_listed_but_not_traversed(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (outside / "private.bin").write_bytes(b"secret")
        link = self.root / "linked-folder"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        entries = self.manager.inventory()
        self.assertEqual(len(entries), 1)
        self.assertTrue(entries[0].symbolic_link)
        self.assertNotIn("private.bin", [item.relative_path for item in entries])

    def test_symlink_library_root_fails_closed(self):
        link = Path(self.temp.name) / "library-link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        manager = StorageQuotaManager(link, 100)
        with self.assertRaises(OSError):
            manager.snapshot()


    def test_symlinked_library_parent_fails_closed(self):
        parent_link = Path(self.temp.name) / "linked-parent"
        try:
            parent_link.symlink_to(self.temp.name, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        manager = StorageQuotaManager(parent_link / "library", 100)
        with self.assertRaises(OSError):
            manager.snapshot()

    def test_missing_library_root_is_a_valid_empty_library(self):
        missing = Path(self.temp.name) / "not-created-yet"
        manager = StorageQuotaManager(missing, 123)
        self.assertEqual(manager.snapshot().remaining_bytes, 123)


    def test_hidden_item_protection_preserves_dot_prefix(self):
        item = self.root / ".important"
        item.write_bytes(b"secret")
        self.manager.protect(".important")
        self.assertTrue(self.manager.inventory()[0].protected)

    def test_session_store_rejects_path_outside_managed_library(self):
        outside = Path(self.temp.name) / "outside"
        with self.assertRaises(ValueError):
            AssistantSessionStore(
                outside, quota_manager=StorageQuotaManager(self.root, 100)
            )


    def test_invalid_quota_and_unsafe_protected_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            StorageQuotaManager(self.root, True)
        with self.assertRaises(ValueError):
            self.manager.protect("../outside")
        with self.assertRaises(ValueError):
            self.manager.set_quota(0)



class StorageSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def test_storage_paths_and_independent_quotas_round_trip(self):
        settings = LibraryStorageSettings(
            conversation_root=str(self.base / "D" / "Conversations"),
            conversation_quota_bytes=10_000,
            archive_root=str(self.base / "E" / "Archive"),
            archive_quota_bytes=4_000,
            backup_root=str(self.base / "F" / "Backups"),
            backup_quota_bytes=2_000,
            warning_ratio=0.9,
        )
        store = LibraryStorageSettingsStore(self.base / "app-config" / "storage.json")
        store.save(settings)
        self.assertEqual(store.load(), settings)


    def test_legacy_directory_detector_distinguishes_empty_and_existing_data(self):
        empty = self.base / "empty"
        empty.mkdir()
        self.assertFalse(directory_has_entries(empty))
        (empty / "old-session.json").write_text("legacy", encoding="utf-8")
        self.assertTrue(directory_has_entries(empty))
        self.assertFalse(directory_has_entries(self.base / "not-created"))

    def test_legacy_directory_detector_fails_closed_on_symlink(self):
        target = self.base / "real-folder"
        target.mkdir()
        link = self.base / "linked-folder"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        with self.assertRaises(ValueError):
            directory_has_entries(link)


    def test_legacy_directory_detector_rejects_symlinked_parent(self):
        from core.storage_settings import directory_has_entries
        external = self.base / "external"
        external.mkdir()
        linked = self.base / "linked-parent"
        try:
            linked.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        with self.assertRaisesRegex(ValueError, "parent|symbolic links"):
            directory_has_entries(linked / "library")

    def test_missing_settings_are_not_fabricated(self):
        store = LibraryStorageSettingsStore(self.base / "missing" / "storage.json")
        self.assertIsNone(store.load())

    def test_invalid_or_overlapping_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            LibraryStorageSettings("relative/conversations", 100)
        with self.assertRaises(ValueError):
            LibraryStorageSettings(
                str(self.base / "Conversations"), 100,
                archive_root=str(self.base / "Conversations" / "Archive"),
            )
        with self.assertRaises(ValueError):
            LibraryStorageSettings(str(self.base / "Conversations"), True)

    def test_corrupt_and_unknown_version_settings_fail_closed(self):
        path = self.base / "storage.json"
        store = LibraryStorageSettingsStore(path)
        path.write_text("{bad json", encoding="utf-8")
        with self.assertRaises(ValueError):
            store.load()
        path.write_text('{"schema_version":99}', encoding="utf-8")
        with self.assertRaises(ValueError):
            store.load()


    def test_settings_file_must_remain_outside_managed_data_roots(self):
        settings = LibraryStorageSettings(
            str(self.base / "Conversations"), 100,
            archive_root=str(self.base / "Archive"),
        )
        store = LibraryStorageSettingsStore(
            self.base / "Conversations" / "settings.json"
        )
        with self.assertRaises(ValueError):
            store.save(settings)

    def test_settings_store_rejects_symbolic_link_config_file(self):
        target = self.base / "real-settings.json"
        target.write_text("{}", encoding="utf-8")
        link = self.base / "linked-settings.json"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        store = LibraryStorageSettingsStore(link)
        with self.assertRaises(ValueError):
            store.load()

    def test_settings_replace_is_atomic_and_leaves_no_temp_files(self):
        store = LibraryStorageSettingsStore(self.base / "settings" / "storage.json")
        first = LibraryStorageSettings(str(self.base / "Conversations"), 100)
        second = LibraryStorageSettings(str(self.base / "Conversations"), 200)
        store.save(first)
        store.save(second)
        self.assertEqual(store.load(), second)
        self.assertEqual(list(store.path.parent.glob(".storage-settings-*.tmp")), [])



class StorageSettingsDialogTests(unittest.TestCase):
    def test_dialog_exposes_locations_quotas_and_destination_free_space(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn("Conversation Library limit", source)
        self.assertIn("Deleted archive limit", source)
        self.assertIn("Recovery backup limit", source)
        self.assertIn("shutil.disk_usage", source)
        self.assertIn("LibraryStorageSettings", source)

    def test_dialog_does_not_silently_change_live_storage_paths(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn("allow_location_change", source)
        self.assertIn("verifies every file", source)
        self.assertIn("StorageMigrationService", source)
        self.assertIn("setReadOnly(not enabled)", source)
        self.assertIn("directory_has_entries", source)
        self.assertIn("existing files will not be adopted or overwritten", source)

    def test_conversation_hub_displays_quota_and_blocks_new_when_full(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/assistant_conversations.py").read_text(encoding="utf-8")
        self.assertIn("Library storage usage and quota", source)
        self.assertIn("usage.full", source)
        self.assertIn("and not self._storage_blocked", source)
        self.assertIn("Recovery backups", source)
        self.assertIn("backup_quota_manager", source)
        self.assertIn("New conversations are paused", source)
        self.assertIn("STORAGE SETTINGS", source)
        self.assertIn("Open MANAGE STORAGE to choose what to remove", source)
        self.assertIn("Nothing is deleted automatically", source)

    def test_window_uses_saved_storage_settings_and_quota_managed_store(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn("LibraryStorageSettingsStore", source)
        self.assertIn("StorageQuotaManager", source)
        self.assertIn("quota_manager=self._assistant_storage_quota_manager", source)
        self.assertIn("backup_directory=storage_settings.backup_root", source)
        self.assertIn("backup_quota_manager=self._assistant_backup_quota_manager", source)
        self.assertIn(
            "storage_quota_manager=self._assistant_storage_quota_manager,\n"
            "                    backup_quota_manager=self._assistant_backup_quota_manager",
            source,
        )
        self.assertIn("backup_changed", source)
        self.assertIn("migrate_legacy_backups", source)
        self.assertIn("on_storage_settings=self._open_assistant_storage_settings", source)




    def test_manual_storage_review_lists_each_profile_and_requires_explicit_selection(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("list_sessions(profile_id=profile_id)", source)
        self.assertIn("ItemIsUserCheckable", source)
        self.assertIn("itemChanged.connect", source)
        self.assertIn("ARCHIVE & DELETE SELECTED", source)
        self.assertIn("DELETE SELECTED WITHOUT BACKUP", source)
        self.assertIn("Pinned items are included only because you explicitly selected them", source)
        self.assertIn("self._on_delete(session.session_id)", source)

class ConversationArchiveUiTests(unittest.TestCase):
    def test_delete_offers_archive_and_requires_explicit_no_backup_choice(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/assistant_conversations.py").read_text(encoding="utf-8")
        self.assertIn("Archive then delete", source)
        self.assertIn("Delete without archive", source)
        self.assertIn("Archive failed", source)
        self.assertIn("Do you explicitly want to delete it without a backup?", source)
        self.assertIn("Archive then clear", source)
        self.assertIn("Clear without archive", source)
        self.assertIn("Do you explicitly want to clear it without a backup?", source)

    def test_archive_browser_supports_search_restore_export_and_permanent_delete(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/conversation_archive_dialog.py").read_text(encoding="utf-8")
        for expected in ("search(", "restore_archived(", "to_markdown(", "confirmed=True"):
            self.assertIn(expected, source)

    def test_window_wires_archive_before_delete_and_archive_browser(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn("archive_before_delete=self._archive_assistant_conversation", source)
        self.assertIn("on_open_archive=self._open_assistant_archive", source)
        self.assertIn("ConversationArchiveStore", source)


class StorageReviewUiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "library"
        self.root.mkdir()
        self.manager = StorageQuotaManager(self.root, 100, warning_ratio=0.8)

    def test_review_dialog_lists_estimates_and_requires_explicit_selection(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("ItemIsUserCheckable", source)
        self.assertIn("estimated", source)
        self.assertIn("2 * len(json.dumps", source)
        self.assertIn("usage.remaining_bytes", source)
        self.assertIn("usage.full", source)
        self.assertIn("usage.warning", source)
        self.assertIn("self._selected()", source)
        self.assertIn("Pinned items are included only because you explicitly selected them.", source)

    def test_review_dialog_has_archive_and_no_backup_cleanup_actions(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("ARCHIVE & DELETE SELECTED", source)
        self.assertIn("DELETE SELECTED WITHOUT BACKUP", source)
        self.assertIn("self._archive_before_delete(session)", source)
        self.assertIn("self._registry.delete(", source)
        self.assertIn("RECOVERY BACKUP", source)
        self.assertIn("LEGACY RECOVERY BACKUP", source)
        self.assertIn("legacy_store._legacy_backup_path(profile_id)", source)
        self.assertIn("self._delete_legacy_backup(profile_id, path)", source)
        self.assertIn("path.lstat()", source)
        self.assertIn("stat.S_ISREG(info.st_mode)", source)
        self.assertIn("quota.snapshot()", source)
        self.assertIn("legacy_backup:", source)
        self.assertIn("self._delete_backup(profile_id, path)", source)
        self.assertIn("last local fallback snapshot", source)
        self.assertIn("has_conversation and not has_backup", source)

    def test_hub_and_window_open_manual_storage_review(self):
        root = Path(__file__).resolve().parents[1]
        hub = (root / "app/gui/assistant_conversations.py").read_text(encoding="utf-8")
        window = (root / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn("MANAGE STORAGE", hub)
        self.assertIn("on_manage_storage=self._open_assistant_storage_review", window)
        self.assertIn("StorageReviewDialog", window)

    def test_audit_returns_usage_and_category_totals_from_one_scan(self):
        conversations = self.root / "Conversations"
        archives = self.root / "Archive"
        conversations.mkdir()
        archives.mkdir()
        (conversations / "one.json").write_bytes(b"a" * 31)
        (conversations / "two.json").write_bytes(b"b" * 19)
        (archives / "old.json").write_bytes(b"c" * 17)
        original_walk = self.manager._walk
        calls = []

        def counted_walk():
            calls.append(True)
            return original_walk()

        self.manager._walk = counted_walk
        audit = self.manager.audit()
        self.assertEqual(len(calls), 1)
        self.assertEqual(audit.usage.used_bytes, 67)
        self.assertEqual(dict(audit.category_bytes), {"Conversations": 50, "Archive": 17})
        self.assertEqual(sum(size for _, size in audit.category_bytes), audit.usage.used_bytes)
        self.assertEqual(audit.entry_count, 3)
        self.assertEqual(audit.entries[0].size_bytes, 31)

    def test_audit_includes_active_reservations_in_remaining_and_warning_state(self):
        (self.root / "existing.bin").write_bytes(b"x" * 60)
        self.manager.set_warning_ratio(0.8)
        with self.manager.reserve(25):
            audit = self.manager.audit()
            self.assertEqual(audit.usage.used_bytes, 60)
            self.assertEqual(audit.usage.reserved_bytes, 25)
            self.assertEqual(audit.usage.remaining_bytes, 15)
            self.assertTrue(audit.usage.warning)
            self.assertFalse(audit.usage.full)

    def test_audit_fails_closed_when_any_library_path_cannot_be_scanned(self):
        (self.root / "valid.bin").write_bytes(b"safe")
        original_walk = self.manager._walk

        def failed_walk():
            raise OSError("simulated unreadable directory")

        self.manager._walk = failed_walk
        with self.assertRaises(OSError):
            self.manager.audit()
        self.manager._walk = original_walk
        self.assertEqual(self.manager.audit().usage.used_bytes, 4)

if __name__ == "__main__":
    unittest.main()
