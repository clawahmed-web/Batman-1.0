"""P208.12 verified storage migration and runtime rebind regressions."""
import tempfile
import os
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from core.storage_migration import StorageMigrationError, StorageMigrationService
from core.storage_settings import LibraryStorageSettings, LibraryStorageSettingsStore


class StorageMigrationRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo_root = Path(__file__).resolve().parents[1]
        self.conversations = self.root / "managed" / "conversations"
        self.archives = self.root / "managed" / "archives"
        self.backups = self.root / "managed" / "backups"
        self.conversations.mkdir(parents=True)
        self.archives.mkdir(parents=True)
        self.backups.mkdir(parents=True)
        self.destination_parent = self.root / "destination"
        self.destination_parent.mkdir()
        self.settings_store = LibraryStorageSettingsStore(self.root / "config" / "storage.json")
        self.settings = LibraryStorageSettings(
            conversation_root=str(self.conversations),
            conversation_quota_bytes=1024 * 1024,
            archive_root=str(self.archives),
            archive_quota_bytes=1024 * 1024,
            backup_root=str(self.backups),
            backup_quota_bytes=1024 * 1024,
        )
        self.settings_store.save(self.settings)

    def tearDown(self):
        self.temp.cleanup()

    def test_migration_verifies_copy_then_switches_settings_and_retains_source(self):
        nested = self.conversations / "profile" / "conversation.json"
        nested.parent.mkdir()
        nested.write_text('{"messages":["kept"]}', encoding="utf-8")
        target = self.destination_parent / "conversations-v2"
        override = replace(self.settings, conversation_root=str(target))
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target, settings_override=override)
        self.assertTrue(result.switched)
        self.assertTrue(result.source_retained)
        self.assertEqual(result.files_copied, 1)
        self.assertEqual((target / "profile" / "conversation.json").read_bytes(), nested.read_bytes())
        self.assertEqual(self.settings_store.load().conversation_root, str(target))
        self.assertTrue(nested.exists())

    def test_successful_migration_writes_manifest_and_audits_both_roots_read_only(self):
        source = self.conversations / "manifested.json"
        source.write_text("manifest payload", encoding="utf-8")
        target = self.destination_parent / "manifested-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target)
        self.assertTrue(result.switched)
        self.assertTrue(result.source_retained)
        self.assertIsNotNone(result.manifest_id)
        self.assertIsNone(result.manifest_error)
        records = service.list_completed_migrations()
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertTrue(record["source_verified"])
        self.assertTrue(record["destination_verified"])
        self.assertTrue(record["destination_active"])
        self.assertEqual(record["files"], 1)
        self.assertEqual(record["bytes"], len(b"manifest payload"))
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())

    def test_completed_manifest_audit_flags_changed_source_without_touching_destination(self):
        source = self.conversations / "changed-source.json"
        source.write_text("original", encoding="utf-8")
        target = self.destination_parent / "changed-source-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target)
        source.write_text("changed after migration", encoding="utf-8")
        record = service.list_completed_migrations()[0]
        self.assertEqual(record["manifest_id"], result.manifest_id)
        self.assertFalse(record["source_verified"])
        self.assertTrue(record["destination_verified"])
        self.assertTrue(source.exists())
        self.assertEqual((target / source.name).read_text(encoding="utf-8"), "original")

    def test_completed_manifest_audit_flags_modified_destination(self):
        source = self.conversations / "changed-destination.json"
        source.write_text("original", encoding="utf-8")
        target = self.destination_parent / "changed-destination-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target)
        (target / source.name).write_text("modified destination", encoding="utf-8")
        record = service.list_completed_migrations()[0]
        self.assertEqual(record["manifest_id"], result.manifest_id)
        self.assertTrue(record["source_verified"])
        self.assertFalse(record["destination_verified"])
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())

    def test_manifest_write_failure_does_not_undo_committed_migration(self):
        source = self.conversations / "manifest-failure.json"
        source.write_text("still migrated", encoding="utf-8")
        target = self.destination_parent / "manifest-failure-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with mock.patch.object(
            service, "_write_completed_manifest", side_effect=OSError("manifest disk unavailable")
        ):
            result = service.migrate("conversations", target)
        self.assertTrue(result.switched)
        self.assertIsNone(result.manifest_id)
        self.assertIn("manifest disk unavailable", result.manifest_error)
        self.assertEqual(self.settings_store.load().conversation_root, str(target))
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())

    def test_recovery_record_collision_never_overwrites_existing_journal(self):
        source = self.conversations / "recovery-collision.json"
        source.write_text("recovery collision", encoding="utf-8")
        target = self.destination_parent / "recovery-collision-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        target.mkdir()
        recovery_id = service._write_recovery_record("conversations", source, target)
        journal_path = service._recovery_directory / (recovery_id + ".json")
        original_journal = journal_path.read_bytes()
        with mock.patch(
            "core.storage_migration.uuid.uuid4",
            return_value=mock.Mock(hex=recovery_id),
        ):
            with self.assertRaisesRegex(StorageMigrationError, "recovery record ID already exists"):
                service._write_recovery_record("conversations", source, target)
        self.assertEqual(journal_path.read_bytes(), original_journal)
        self.assertEqual(
            list(service._recovery_directory.glob(".pending-*.tmp")), []
        )
        self.assertTrue(source.exists())

    def test_completed_manifest_collision_never_overwrites_existing_audit_record(self):
        source = self.conversations / "manifest-collision.json"
        source.write_text("manifest collision", encoding="utf-8")
        target = self.destination_parent / "manifest-collision-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target)
        manifest_path = service._completed_manifest_directory / (result.manifest_id + ".json")
        original_manifest = manifest_path.read_bytes()
        files, total = service._scan(target)
        digests = {
            relative.as_posix(): service._digest(path)
            for path, relative, _size, _mtime in files
        }
        with mock.patch(
            "core.storage_migration.uuid.uuid4",
            return_value=mock.Mock(hex=result.manifest_id),
        ):
            with self.assertRaisesRegex(StorageMigrationError, "ID already exists"):
                service._write_completed_manifest(
                    "conversations", source, target, files, digests, total
                )
        self.assertEqual(manifest_path.read_bytes(), original_manifest)
        self.assertEqual(
            list(service._completed_manifest_directory.glob(".pending-*.tmp")), []
        )
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())

    def test_completed_manifest_rejects_tampered_path_traversal_entries(self):
        import json
        source = self.conversations / "tamper-manifest.json"
        source.write_text("manifest", encoding="utf-8")
        target = self.destination_parent / "tamper-manifest-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target)
        manifest_path = (
            service._completed_manifest_directory / (result.manifest_id + ".json")
        )
        record = json.loads(manifest_path.read_text(encoding="utf-8"))
        record["files"][0]["path"] = "../outside.json"
        manifest_path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(StorageMigrationError, "unsafe or duplicate path"):
            service.list_completed_migrations()
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())

    def test_completed_manifest_rejects_windows_path_traversal_entries(self):
        import json
        source = self.conversations / "tamper-windows-manifest.json"
        source.write_text("manifest", encoding="utf-8")
        target = self.destination_parent / "tamper-windows-manifest-target"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        result = service.migrate("conversations", target)
        manifest_path = (
            service._completed_manifest_directory / (result.manifest_id + ".json")
        )
        record = json.loads(manifest_path.read_text(encoding="utf-8"))
        record["files"][0]["path"] = "..\\outside.json"
        manifest_path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(StorageMigrationError, "unsafe or duplicate path"):
            service.list_completed_migrations()
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())

    def test_destination_must_be_new_and_non_overlapping(self):
        (self.destination_parent / "already-there").mkdir()
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with self.assertRaisesRegex(StorageMigrationError, "already exists"):
            service.migrate("conversations", self.destination_parent / "already-there")
        with self.assertRaisesRegex(StorageMigrationError, "separate, non-overlapping"):
            service.migrate("conversations", self.conversations / "nested")

    def test_destination_cannot_overlap_another_managed_category(self):
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with self.assertRaisesRegex(StorageMigrationError, "overlaps another managed storage category"):
            service.migrate("conversations", self.archives / "nested")

    def test_destination_quota_is_checked_before_copy_or_settings_switch(self):
        source = self.conversations / "larger.json"
        source.write_text("x" * 2048, encoding="utf-8")
        target = self.destination_parent / "too-small"
        override = replace(
            self.settings, conversation_root=str(target), conversation_quota_bytes=1024
        )
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with self.assertRaisesRegex(StorageMigrationError, "Destination quota is too small"):
            service.migrate("conversations", target, settings_override=override)
        self.assertFalse(target.exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))

    def test_source_symlink_file_is_rejected_without_switch(self):
        target = self.destination_parent / "symlink-target"
        outside = self.root / "outside.txt"
        outside.write_text("outside", encoding="utf-8")
        link = self.conversations / "linked.txt"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this runner")
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with self.assertRaisesRegex(StorageMigrationError, "regular files"):
            service.migrate("conversations", target)
        self.assertFalse(target.exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))

    def test_source_mutation_during_copy_aborts_and_removes_staging(self):
        source = self.conversations / "mutable.json"
        source.write_text("before", encoding="utf-8")
        target = self.destination_parent / "mutated-target"
        original_copy = __import__("shutil").copy2

        def copy_then_mutate(src, dst):
            result = original_copy(src, dst)
            Path(src).write_text("after mutation", encoding="utf-8")
            return result

        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with mock.patch("core.storage_migration.shutil.copy2", side_effect=copy_then_mutate):
            with self.assertRaisesRegex(StorageMigrationError, "changed during migration"):
                service.migrate("conversations", target)
        self.assertFalse(target.exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))

    def test_settings_activation_failure_reports_verified_destination_and_keeps_old_root(self):
        source = self.conversations / "keep.txt"
        source.write_text("safe copy", encoding="utf-8")
        target = self.destination_parent / "activation-failure"
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with mock.patch.object(self.settings_store, "save", side_effect=OSError("settings disk unavailable")):
            with self.assertRaises(StorageMigrationError) as caught:
                service.migrate("conversations", target)
        self.assertIn(str(target), str(caught.exception))
        self.assertTrue((target / "keep.txt").exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))
        self.assertTrue(source.exists())

    def test_archive_and_backup_roots_use_the_same_verified_migration_contract(self):
        for kind, old_root, field in (
            ("archive", self.archives, "archive_root"),
            ("backups", self.backups, "backup_root"),
        ):
            with self.subTest(kind=kind):
                (old_root / "owned.json").write_text(kind, encoding="utf-8")
                target = self.destination_parent / (kind + "-v2")
                override = replace(self.settings, **{field: str(target)})
                result = StorageMigrationService(
                    self.settings_store, safety_margin_bytes=0
                ).migrate(kind, target, settings_override=override)
                self.assertTrue(result.switched)
                self.assertTrue(result.source_retained)
                self.assertEqual((target / "owned.json").read_text(encoding="utf-8"), kind)
                self.settings = self.settings_store.load()

    def _create_pending_recovery(self, target_name):
        source_file = self.conversations / "recover-me.json"
        source_file.write_text('{"safe":true}', encoding="utf-8")
        target = self.destination_parent / target_name
        override = replace(self.settings, conversation_root=str(target))
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        with mock.patch.object(
            self.settings_store, "save", side_effect=OSError("settings disk unavailable")
        ):
            with self.assertRaisesRegex(StorageMigrationError, "Recovery ID:"):
                service.migrate("conversations", target, settings_override=override)
        records = service.list_pending_recoveries()
        self.assertEqual(len(records), 1)
        return service, records[0], target, source_file

    def test_pending_recovery_can_activate_verified_copy_without_deleting_source(self):
        service, record, target, source = self._create_pending_recovery("recover-activate")
        self.assertEqual(record["files"], 1)
        self.assertGreater(record["bytes"], 0)
        result = service.resolve_pending_recovery(record["recovery_id"], action="activate")
        self.assertEqual(result.status, "activated")
        self.assertIsNotNone(result.manifest_id)
        self.assertIsNone(result.manifest_error)
        completed = service.list_completed_migrations()
        self.assertEqual(len(completed), 1)
        self.assertTrue(completed[0]["destination_verified"])
        self.assertTrue(completed[0]["source_verified"])
        self.assertTrue(completed[0]["destination_active"])
        self.assertEqual(Path(self.settings_store.load().conversation_root), target)
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(service.list_pending_recoveries(), ())

    def test_recovery_blocks_activation_when_original_source_changed_after_copy(self):
        service, record, target, source = self._create_pending_recovery("recover-source-stale")
        source.write_text('{"newer":"source data"}', encoding="utf-8")
        pending = service.list_pending_recoveries()
        self.assertEqual(len(pending), 1)
        self.assertTrue(pending[0]["destination_verified"])
        self.assertFalse(pending[0]["source_verified"])
        with self.assertRaisesRegex(StorageMigrationError, "Original source changed"):
            service.resolve_pending_recovery(record["recovery_id"], action="activate")
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_source_digest_detects_same_size_edit_with_restored_mtime(self):
        service, record, target, source = self._create_pending_recovery("recover-source-digest")
        original_stat = source.stat()
        source.write_text('{"evil":true}', encoding="utf-8")
        self.assertEqual(source.stat().st_size, original_stat.st_size)
        import os
        os.utime(source, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        with self.assertRaisesRegex(StorageMigrationError, "Original source changed"):
            service.resolve_pending_recovery(record["recovery_id"], action="activate")
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertTrue((target / source.name).exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_source_inventory_detects_added_file(self):
        service, record, target, source = self._create_pending_recovery("recover-source-added")
        added = source.parent / "newer-conversation.json"
        added.write_text('{"new":true}', encoding="utf-8")
        with self.assertRaisesRegex(StorageMigrationError, "Original source changed"):
            service.resolve_pending_recovery(record["recovery_id"], action="activate")
        self.assertTrue(added.exists())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)

    def test_recovery_source_inventory_detects_removed_file(self):
        service, record, target, source = self._create_pending_recovery("recover-source-removed")
        source.unlink()
        with self.assertRaisesRegex(StorageMigrationError, "Original source changed"):
            service.resolve_pending_recovery(record["recovery_id"], action="activate")
        self.assertTrue((target / source.name).exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)

    def test_recovery_nested_source_directory_replacement_during_scan_is_rejected(self):
        service, record, target, source = self._create_pending_recovery("recover-nested-source-race")
        nested = source.parent / "empty-nested"
        nested.mkdir()
        (target / nested.name).mkdir()
        original_scan = service._scan
        moved = self.root / "original-nested-source-directory"
        replaced = {"value": False}

        def scan_then_replace(path):
            result = original_scan(path)
            if Path(path) == source.parent and not replaced["value"]:
                replaced["value"] = True
                nested.rename(moved)
                nested.mkdir()
            return result

        with mock.patch.object(service, "_scan", side_effect=scan_then_replace):
            with self.assertRaisesRegex(StorageMigrationError, "recovery directory"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertTrue(replaced["value"])
        self.assertTrue(moved.is_dir())
        self.assertTrue(nested.is_dir())
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_nested_destination_directory_replacement_during_scan_is_rejected(self):
        service, record, target, source = self._create_pending_recovery("recover-nested-destination-race")
        nested = target / "empty-nested"
        nested.mkdir()
        (source.parent / nested.name).mkdir()
        original_scan = service._scan
        moved = self.root / "original-nested-destination-directory"
        replaced = {"value": False}

        def scan_then_replace(path):
            result = original_scan(path)
            if Path(path) == target and not replaced["value"]:
                replaced["value"] = True
                nested.rename(moved)
                nested.mkdir()
            return result

        with mock.patch.object(service, "_scan", side_effect=scan_then_replace):
            with self.assertRaisesRegex(StorageMigrationError, "recovery directory"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertTrue(replaced["value"])
        self.assertTrue(moved.is_dir())
        self.assertTrue(nested.is_dir())
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_source_root_replacement_during_scan_is_rejected(self):
        service, record, target, source = self._create_pending_recovery("recover-source-root-race")
        original_scan = service._scan
        moved_source = self.root / "original-source-after-root-swap"
        replaced = {"value": False}

        def scan_then_replace(path):
            result = original_scan(path)
            if Path(path) == source.parent and not replaced["value"]:
                replaced["value"] = True
                source.parent.rename(moved_source)
                source.parent.mkdir()
            return result

        with mock.patch.object(service, "_scan", side_effect=scan_then_replace):
            with self.assertRaisesRegex(StorageMigrationError, "folder was replaced"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertTrue(replaced["value"])
        self.assertTrue((moved_source / source.name).exists())
        self.assertTrue(source.parent.is_dir())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_destination_root_replacement_during_scan_is_rejected(self):
        service, record, target, source = self._create_pending_recovery("recover-destination-root-race")
        original_scan = service._scan
        moved_target = self.root / "original-destination-after-root-swap"
        replaced = {"value": False}

        def scan_then_replace(path):
            result = original_scan(path)
            if Path(path) == target and not replaced["value"]:
                replaced["value"] = True
                target.rename(moved_target)
                target.mkdir()
            return result

        with mock.patch.object(service, "_scan", side_effect=scan_then_replace):
            with self.assertRaisesRegex(StorageMigrationError, "folder was replaced"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertTrue(replaced["value"])
        self.assertTrue((moved_target / source.name).exists())
        self.assertTrue(target.is_dir())
        self.assertTrue(source.exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_source_symlink_swap_before_open_is_rejected(self):
        import os

        service, record, target, source = self._create_pending_recovery("recover-source-symlink-race")
        external = self.root / "outside-source.json"
        external.write_text('{"outside":"must-not-be-read"}', encoding="utf-8")
        original_open = os.open
        swapped = {"value": False}

        def swap_then_open(path, flags, *args, **kwargs):
            if Path(path) == source and not swapped["value"]:
                swapped["value"] = True
                source.unlink()
                try:
                    source.symlink_to(external)
                except OSError as exc:
                    self.skipTest(f"symlink creation is unavailable on this platform: {exc}")
            return original_open(path, flags, *args, **kwargs)

        with mock.patch("core.storage_migration.os.open", side_effect=swap_then_open):
            with self.assertRaisesRegex(StorageMigrationError, "regular file|changed|unsafe"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertTrue(swapped["value"])
        self.assertTrue(source.is_symlink())
        self.assertEqual(external.read_text(encoding="utf-8"), '{"outside":"must-not-be-read"}')
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertTrue((target / source.name).exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_source_replacement_during_hash_is_rejected(self):
        import os

        service, record, target, source = self._create_pending_recovery("recover-source-replacement-during-hash")
        external = self.root / "outside-source-during-read.json"
        external.write_text('{"outside":"must-not-be-used"}', encoding="utf-8")
        original_read = os.read
        replaced = {"value": False}

        def read_then_replace(descriptor, size):
            if not replaced["value"]:
                replaced["value"] = True
                source.unlink()
                try:
                    source.symlink_to(external)
                except OSError as exc:
                    self.skipTest(f"symlink creation is unavailable on this platform: {exc}")
            return original_read(descriptor, size)

        with mock.patch("core.storage_migration.os.read", side_effect=read_then_replace):
            with self.assertRaisesRegex(StorageMigrationError, "regular file|changed|unsafe"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertTrue(replaced["value"])
        if os.name != "nt":
            # Windows resolves the replacement differently: the rejection still happens,
            # but the source file is restored rather than left as a symbolic link.
            self.assertTrue(source.is_symlink())
        self.assertEqual(external.read_text(encoding="utf-8"), '{"outside":"must-not-be-used"}')
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertTrue((target / source.name).exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_rechecks_source_after_settings_switch_and_rolls_back_if_changed(self):
        service, record, target, source = self._create_pending_recovery("recover-source-race")
        original_save = self.settings_store.save

        def save_then_mutate(settings):
            original_save(settings)
            if Path(settings.conversation_root) == target:
                source.write_text('{"changed_during_switch":true}', encoding="utf-8")

        with mock.patch.object(self.settings_store, "save", side_effect=save_then_mutate):
            with self.assertRaisesRegex(StorageMigrationError, "original storage root was restored"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertEqual(source.read_text(encoding="utf-8"), '{"changed_during_switch":true}')
        self.assertTrue((target / source.name).exists())
        pending = service.list_pending_recoveries()
        self.assertEqual(len(pending), 1)
        self.assertFalse(pending[0]["source_verified"])

    def test_recovery_keeps_both_folders_and_journal_if_source_race_rollback_fails(self):
        service, record, target, source = self._create_pending_recovery("recover-source-race-rollback-fails")
        original_save = self.settings_store.save

        def save_then_fail_rollback(settings):
            if Path(settings.conversation_root) == target:
                original_save(settings)
                source.write_text('{"changed_during_switch":true}', encoding="utf-8")
                return
            raise OSError("settings rollback disk failure")

        with mock.patch.object(self.settings_store, "save", side_effect=save_then_fail_rollback):
            with self.assertRaisesRegex(StorageMigrationError, "rollback failed"):
                service.resolve_pending_recovery(record["recovery_id"], action="activate")

        self.assertEqual(Path(self.settings_store.load().conversation_root), target)
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_can_discard_verified_duplicate_after_source_changed(self):
        service, record, target, source = self._create_pending_recovery("recover-source-discard")
        source.write_text('{"newer":"source data"}', encoding="utf-8")
        result = service.resolve_pending_recovery(record["recovery_id"], action="discard")
        self.assertEqual(result.status, "discarded")
        self.assertTrue(source.exists())
        self.assertEqual(source.read_text(encoding="utf-8"), '{"newer":"source data"}')
        self.assertFalse(target.exists())
        self.assertEqual(Path(self.settings_store.load().conversation_root), source.parent)
        self.assertEqual(service.list_pending_recoveries(), ())

    def test_recovery_source_change_ui_blocks_activation_but_allows_safe_copy_discard(self):
        source = (self.repo_root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn('"SOURCE CHANGED · ACTIVATION BLOCKED"', source)
        self.assertIn('actions = ["Discard copied folder (original remains active)", "Cancel"]', source)
        self.assertIn('elif not record.get("source_verified")', source)
        self.assertIn('"Keep and activate copied folder"', source)

    def test_recovery_activation_manifest_failure_keeps_retryable_journal(self):
        service, record, target, source = self._create_pending_recovery("recover-manifest-retry")
        with mock.patch.object(
            service, "_write_completed_manifest_from_recovery",
            side_effect=OSError("manifest store temporarily unavailable"),
        ):
            result = service.resolve_pending_recovery(
                record["recovery_id"], action="activate"
            )
        self.assertEqual(result.status, "activated")
        self.assertIsNone(result.manifest_id)
        self.assertIn("temporarily unavailable", result.manifest_error)
        self.assertEqual(Path(self.settings_store.load().conversation_root), target)
        self.assertTrue(source.exists())
        pending = service.list_pending_recoveries()
        self.assertEqual(len(pending), 1)
        self.assertTrue(pending[0]["destination_active"])
        retried = service.resolve_pending_recovery(
            record["recovery_id"], action="activate"
        )
        self.assertEqual(retried.status, "already-active")
        self.assertIsNotNone(retried.manifest_id)
        self.assertIsNone(retried.manifest_error)
        self.assertEqual(service.list_pending_recoveries(), ())
        completed = service.list_completed_migrations()
        self.assertEqual(len(completed), 1)
        self.assertTrue(completed[0]["destination_verified"])
        self.assertTrue(completed[0]["source_verified"])
        self.assertTrue(completed[0]["destination_active"])

    def test_active_recovery_ui_offers_audit_retry_not_destructive_discard(self):
        source = (self.repo_root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn('"ACTIVE ROOT · AUDIT RETRY AVAILABLE"', source)
        self.assertIn('actions = ["Retry completed migration audit", "Cancel"]', source)
        self.assertIn("result.manifest_error", source)
        self.assertIn("result.journal_error", source)
        self.assertIn("Both folders and the recovery journal have been preserved", source)
        self.assertIn("without rewriting the existing audit manifest", source)
        self.assertIn("Reopen Storage Settings and retry the completed migration audit", source)

    def test_recovery_rejects_windows_path_traversal_in_persisted_inventory(self):
        import json
        service, record, target, source = self._create_pending_recovery("recover-windows-path")
        journal = service._recovery_directory / (record["recovery_id"] + ".json")
        payload = json.loads(journal.read_text(encoding="utf-8"))
        payload["files"][0]["path"] = "..\\outside.json"
        journal.write_text(json.dumps(payload), encoding="utf-8")
        pending = service.list_pending_recoveries()
        self.assertEqual(len(pending), 1)
        self.assertFalse(pending[0]["destination_verified"])
        self.assertTrue(source.exists())
        self.assertTrue((target / source.name).exists())
        self.assertTrue(journal.exists())

    def test_pending_recovery_can_discard_only_verified_copy_and_keep_original(self):
        service, record, target, source = self._create_pending_recovery("recover-discard")
        result = service.resolve_pending_recovery(record["recovery_id"], action="discard")
        self.assertEqual(result.status, "discarded")
        self.assertFalse(target.exists())
        self.assertTrue(source.exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))
        self.assertEqual(service.list_pending_recoveries(), ())

    def test_recovery_refuses_modified_copy_and_preserves_both_folders_and_journal(self):
        service, record, target, source = self._create_pending_recovery("recover-tamper")
        (target / source.name).write_text("modified after migration", encoding="utf-8")
        with self.assertRaisesRegex(StorageMigrationError, "no longer matches"):
            service.resolve_pending_recovery(record["recovery_id"], action="discard")
        self.assertTrue(target.exists())
        self.assertTrue(source.exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_refuses_if_configured_source_root_changed(self):
        service, record, target, source = self._create_pending_recovery("recover-stale")
        alternate = self.root / "managed" / "alternate"
        alternate.mkdir()
        self.settings_store.save(replace(self.settings_store.load(), conversation_root=str(alternate)))
        with self.assertRaisesRegex(StorageMigrationError, "requires manual review"):
            service.resolve_pending_recovery(record["recovery_id"], action="activate")
        self.assertTrue(target.exists())
        self.assertTrue(source.exists())

    def test_recovery_refuses_destination_that_overlaps_another_managed_root(self):
        (self.archives / "owned.json").write_text("archive data", encoding="utf-8")
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        recovery_id = service._write_recovery_record(
            "conversations", self.conversations, self.archives
        )
        with self.assertRaisesRegex(StorageMigrationError, "overlaps another managed"):
            service.resolve_pending_recovery(recovery_id, action="discard")
        self.assertTrue((self.archives / "owned.json").exists())
        self.assertEqual(len(service.list_pending_recoveries()), 1)

    def test_recovery_refuses_nested_destination_inside_original_source(self):
        nested = self.conversations / "nested-destination"
        nested.mkdir()
        (nested / "owned.json").write_text("original data", encoding="utf-8")
        service = StorageMigrationService(self.settings_store, safety_margin_bytes=0)
        recovery_id = service._write_recovery_record(
            "conversations", self.conversations, nested
        )
        with self.assertRaisesRegex(StorageMigrationError, "paths are invalid or overlapping"):
            service.resolve_pending_recovery(recovery_id, action="discard")
        self.assertTrue((nested / "owned.json").exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))

    def test_recovery_rejects_invalid_action_and_identifier(self):
        service, record, target, source = self._create_pending_recovery("recover-invalid")
        with self.assertRaisesRegex(ValueError, "action must be"):
            service.resolve_pending_recovery(record["recovery_id"], action="delete")
        with self.assertRaisesRegex(ValueError, "Invalid migration recovery ID"):
            service.resolve_pending_recovery("../escape", action="discard")
        self.assertTrue(target.exists())
        self.assertTrue(source.exists())

    def test_recovery_activation_refreshes_dialog_model_and_accepts_for_runtime_rebind(self):
        source = (self.repo_root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        activation = source.index('if result.status in {"activated", "already-active"}:')
        refresh = source.index("refreshed = self._store.load()", activation)
        model_update = source.index("self._settings = refreshed", refresh)
        accept = source.index("self.accept()", model_update)
        self.assertLess(activation, refresh)
        self.assertLess(refresh, model_update)
        self.assertLess(model_update, accept)
        self.assertIn("self._current = refreshed", source[model_update:accept])
        self.assertIn("self._conversation_path.setText(refreshed.conversation_root)", source[model_update:accept])
        self.assertIn("self._backup_path.setText(refreshed.backup_root or \"\")", source[model_update:accept])

    def test_recovery_activation_has_safe_runtime_rebind_fallback_if_settings_reload_fails(self):
        source = (self.repo_root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn("except (OSError, ValueError, RuntimeError):", source)
        self.assertIn("refreshed = replace(", source)
        self.assertIn('field = {\n                    "conversations": "conversation_root"', source)
        self.assertIn('self.accept()', source)

    def test_pending_recovery_reconciles_current_source_and_verified_destination_bytes(self):
        service, record, target, source = self._create_pending_recovery("recover-reconcile")
        self.assertTrue(record["destination_verified"])
        self.assertEqual(record["source_files"], 1)
        self.assertEqual(record["destination_files"], 1)
        self.assertEqual(record["source_bytes"], source.stat().st_size)
        self.assertEqual(record["destination_bytes"], (target / source.name).stat().st_size)
        self.assertEqual(record["bytes"], record["destination_bytes"])
        self.assertEqual(record["files"], record["destination_files"])

    def test_pending_recovery_marks_modified_destination_unverified_without_deleting_either_copy(self):
        service, record, target, source = self._create_pending_recovery("recover-reconcile-tamper")
        (target / source.name).write_text("tampered", encoding="utf-8")
        refreshed = service.list_pending_recoveries()[0]
        self.assertFalse(refreshed["destination_verified"])
        self.assertIsNotNone(refreshed["verification_error"])
        self.assertTrue(source.exists())
        self.assertTrue(target.exists())
        self.assertEqual(self.settings_store.load().conversation_root, str(self.conversations))

    def test_recovery_review_displays_source_and_destination_measurements_and_blocks_unverified_actions(self):
        source = (self.repo_root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn("source now {item['source_files']} file(s)", source)
        self.assertIn("verified copy {item['destination_files']} file(s)", source)
        self.assertIn('if not record.get("destination_verified"):', source)
        self.assertIn("will not activate or delete this copy automatically", source)

    def test_recovery_ui_exposes_review_and_explicit_discard_confirmation(self):
        source = (self.repo_root / "app/gui/storage_settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn('Review interrupted storage migrations', source)
        self.assertIn('service.list_pending_recoveries()', source)
        self.assertIn('action=operation', source)
        self.assertIn('Permanently discard copied folder?', source)
        self.assertIn('QMessageBox.StandardButton.No', source)

    def test_runtime_rebind_discards_stale_session_store_and_reports_migration(self):
        source = (self.repo_root / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn("self._assistant_session_registry = None", source)
        self.assertIn("self._assistant_session_store = None", source)
        self.assertIn("migration = dialog.migration_result", source)
        self.assertIn("migration.files_copied", source)
        self.assertIn("migration.new_root", source)
        self.assertIn("migration.old_root", source)

    def test_archive_only_migration_reports_verified_copy_details(self):
        source = (self.repo_root / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn("if archive_changed and dialog.migration_result is not None:", source)
        self.assertIn('"Archive storage updated"', source)
        self.assertIn("migration.files_copied", source)

    def test_activation_error_names_the_orphaned_verified_copy(self):
        source = (self.repo_root / "app/core/storage_migration.py").read_text(encoding="utf-8")
        self.assertIn('"Verified copy exists at " + str(target)', source)
        self.assertIn("source folder was retained", source)


if __name__ == "__main__":
    unittest.main()
