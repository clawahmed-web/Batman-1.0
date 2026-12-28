"""P208.3: validated local conversation backup and recovery behavior."""
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry


class SessionBackupRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "sessions"
        self.store = AssistantSessionStore(self.directory)
        self.registry = AssistantSessionRegistry(
            lambda profile: profile in {"jarvis", "edith"},
            max_sessions=16,
            max_messages_per_session=20,
        )

    def test_corrupt_primary_recovers_last_valid_profile_snapshot(self):
        session = self.registry.create("jarvis", title="Research")
        self.store.save("jarvis", [session])
        self.registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        latest = self.registry.get(session.session_id, profile_id="jarvis")
        self.store.save("jarvis", [latest])

        primary = self.store._path("jarvis")
        backup = self.store._backup_path("jarvis")
        self.assertTrue(backup.exists())
        primary.write_text("{corrupt", encoding="utf-8")

        restored = self.store.load("jarvis")
        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0].session_id, session.session_id)
        self.assertEqual(restored[0].title, "Research")
        self.assertEqual(restored[0].messages, ())
        self.assertEqual(self.store.recovered_profiles, ("jarvis",))

    def test_valid_primary_is_preferred_over_older_backup(self):
        session = self.registry.create("jarvis")
        self.store.save("jarvis", [session])
        self.registry.append_exchange(session.session_id, "jarvis", "Q", "A")
        self.store.save("jarvis", [self.registry.get(session.session_id, profile_id="jarvis")])

        loaded = self.store.load("jarvis")
        self.assertEqual(len(loaded[0].messages), 2)
        self.assertEqual(self.store.recovered_profiles, ())

    def test_first_snapshot_has_no_backup_until_a_second_valid_save(self):
        session = self.registry.create("edith")
        self.store.save("edith", [session])
        self.assertFalse(self.store._backup_path("edith").exists())
        self.store.save("edith", [session])
        self.assertTrue(self.store._backup_path("edith").exists())

    def test_clear_history_updates_backup_so_erased_messages_cannot_return(self):
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            store=self.store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis")
        registry.append_exchange(session.session_id, "jarvis", "Private question", "Private answer")
        registry.clear_history(session.session_id, profile_id="jarvis")
        self.store._path("jarvis").write_text("damaged", encoding="utf-8")

        restored = self.store.load("jarvis")
        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0].messages, ())
        self.assertEqual(self.store.recovered_profiles, ("jarvis",))

    def test_failed_clear_commit_restores_previous_backup_and_memory(self):
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            store=self.store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis")
        registry.append_exchange(session.session_id, "jarvis", "Question", "Answer")
        registry.rename(session.session_id, profile_id="jarvis", title="Before clear")
        primary = self.store._path("jarvis")
        backup = self.store._backup_path("jarvis")
        previous_primary = primary.read_bytes()
        previous_backup = backup.read_bytes()
        real_replace = __import__("os").replace

        def fail_primary_replace(source, destination):
            if Path(destination) == primary:
                raise OSError("simulated primary commit failure")
            return real_replace(source, destination)

        with patch("core.assistant_session_store.os.replace", side_effect=fail_primary_replace):
            with self.assertRaisesRegex(RuntimeError, "could not be cleared"):
                registry.clear_history(session.session_id, profile_id="jarvis")

        self.assertEqual(primary.read_bytes(), previous_primary)
        self.assertEqual(backup.read_bytes(), previous_backup)
        self.assertEqual(len(registry.get(session.session_id, profile_id="jarvis").messages), 2)

    def test_delete_updates_backup_so_deleted_session_cannot_return(self):
        registry = AssistantSessionRegistry(
            lambda profile: profile == "jarvis",
            store=self.store,
            restore_profiles=("jarvis",),
        )
        session = registry.create("jarvis")
        registry.append_exchange(session.session_id, "jarvis", "Private question", "Private answer")
        self.assertTrue(registry.delete(session.session_id, profile_id="jarvis"))
        self.store._path("jarvis").write_text("damaged", encoding="utf-8")

        self.assertEqual(self.store.load("jarvis"), ())
        self.assertEqual(self.store.recovered_profiles, ("jarvis",))

    def test_store_delete_removes_primary_and_backup(self):
        session = self.registry.create("edith")
        self.store.save("edith", [session])
        self.store.save("edith", [session])
        self.assertTrue(self.store._path("edith").exists())
        self.assertTrue(self.store._backup_path("edith").exists())
        self.assertTrue(self.store.delete("edith"))
        self.assertFalse(self.store._path("edith").exists())
        self.assertFalse(self.store._backup_path("edith").exists())
        self.assertTrue(self.store._deleted_path("edith").exists())
        self.assertFalse(self.store.delete("edith"))

    def test_corrupt_primary_and_backup_fail_closed(self):
        session = self.registry.create("jarvis")
        self.store.save("jarvis", [session])
        self.store.save("jarvis", [session])
        self.store._path("jarvis").write_text("{broken primary", encoding="utf-8")
        self.store._backup_path("jarvis").write_text("{broken backup", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Primary and backup"):
            self.store.load("jarvis")

    def test_failed_primary_replace_keeps_previous_primary_and_backup_valid(self):
        session = self.registry.create("jarvis", title="Before")
        self.store.save("jarvis", [session])
        previous = self.store._path("jarvis").read_bytes()
        changed = self.registry.rename(session.session_id, profile_id="jarvis", title="After")
        real_replace = __import__("os").replace

        def fail_primary_replace(source, destination):
            if Path(destination) == self.store._path("jarvis"):
                raise OSError("simulated replace failure")
            return real_replace(source, destination)

        with patch("core.assistant_session_store.os.replace", side_effect=fail_primary_replace):
            with self.assertRaises(OSError):
                self.store.save("jarvis", [changed])

        self.assertEqual(self.store._path("jarvis").read_bytes(), previous)
        self.assertEqual(self.store.load("jarvis")[0].title, "Before")
        self.assertEqual(self.store._backup_path("jarvis").read_bytes(), previous)
        self.assertEqual(list(self.directory.glob("*.tmp")), [])

    def test_recovery_is_profile_scoped(self):
        jarvis = self.registry.create("jarvis")
        edith = self.registry.create("edith")
        self.store.save("jarvis", [jarvis])
        self.store.save("jarvis", [jarvis])
        self.store.save("edith", [edith])
        self.store._path("jarvis").write_text("not-json", encoding="utf-8")

        self.assertEqual(self.store.load("edith")[0].profile_id, "edith")
        self.assertEqual(self.store.load("jarvis")[0].profile_id, "jarvis")
        self.assertEqual(self.store.recovered_profiles, ("jarvis",))

    def test_save_after_recovery_repairs_primary_without_rotating_corrupt_file(self):
        session = self.registry.create("jarvis")
        self.store.save("jarvis", [session])
        self.store.save("jarvis", [session])
        self.store._path("jarvis").write_text("broken", encoding="utf-8")
        recovered = self.store.load("jarvis")
        self.assertEqual(len(recovered), 1)
        self.store.save("jarvis", recovered)
        self.assertEqual(self.store.recovered_profiles, ())
        self.assertEqual(self.store.load("jarvis"), recovered)
        self.assertNotEqual(self.store._path("jarvis").read_text(encoding="utf-8"), "broken")

    def test_delete_tombstone_blocks_backup_resurrection_when_unlink_fails(self):
        session = self.registry.create("jarvis")
        self.store.save("jarvis", [session])
        self.store.save("jarvis", [session])
        self.store._path("jarvis").write_text("corrupt", encoding="utf-8")
        self.assertEqual(self.store.load("jarvis"), (session,))
        self.assertEqual(self.store.recovered_profiles, ("jarvis",))
        backup = self.store._backup_path("jarvis")
        original_unlink = Path.unlink

        def fail_backup_unlink(path, *args, **kwargs):
            if path == backup:
                raise OSError("simulated backup unlink failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_backup_unlink):
            with self.assertRaisesRegex(OSError, "backup unlink failure"):
                self.store.delete("jarvis")

        self.assertTrue(self.store._deleted_path("jarvis").exists())
        self.assertTrue(backup.exists())
        self.assertEqual(self.store.recovered_profiles, ())
        self.assertEqual(self.store.load("jarvis"), ())

    def test_explicit_save_reactivates_deleted_profile_without_stale_backup(self):
        self.registry.create("jarvis", title="Old")
        old_session = self.registry.list_sessions(profile_id="jarvis")[0]
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        backup = self.store._backup_path("jarvis")
        original_unlink = Path.unlink

        def fail_backup_unlink(path, *args, **kwargs):
            if path == backup:
                raise OSError("simulated backup unlink failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_backup_unlink):
            with self.assertRaisesRegex(OSError, "backup unlink failure"):
                self.store.delete("jarvis")

        new_session = self.registry.create("jarvis", title="New")
        self.store.save("jarvis", [new_session])
        self.assertFalse(self.store._deleted_path("jarvis").exists())
        self.assertFalse(backup.exists())
        self.assertEqual(self.store.load("jarvis"), (new_session,))

    def test_tombstone_survives_store_restart_and_blocks_backup_recovery(self):
        session = self.registry.create("edith")
        self.store.save("edith", [session])
        self.store.save("edith", [session])
        backup = self.store._backup_path("edith")
        original_unlink = Path.unlink

        def fail_primary_unlink(path, *args, **kwargs):
            if path == self.store._path("edith"):
                raise OSError("simulated primary unlink failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_primary_unlink):
            with self.assertRaisesRegex(OSError, "primary unlink failure"):
                self.store.delete("edith")

        self.assertTrue(self.store._path("edith").exists())
        self.assertTrue(backup.exists())
        restarted_store = AssistantSessionStore(self.directory)
        self.assertEqual(restarted_store.load("edith"), ())
        self.assertEqual(restarted_store.recovered_profiles, ())

    def test_delete_supersedes_interrupted_clear_and_removes_clear_marker(self):
        old_session = self.registry.create("jarvis", title="Transcript being cleared")
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        clearing = self.store._clearing_path("jarvis")
        self.store._atomic_write(
            clearing,
            b'{"schema_version":1,"profile_id":"jarvis"}',
        )
        self.assertTrue(clearing.exists())

        self.assertTrue(self.store.delete("jarvis"))
        self.assertTrue(self.store._deleted_path("jarvis").exists())
        self.assertFalse(clearing.exists())
        self.assertEqual(self.store.load("jarvis"), ())

        # A later explicit save may reactivate the profile, but only with new data.
        fresh_session = self.registry.create("jarvis", title="Fresh after deletion")
        self.store.save("jarvis", [fresh_session])
        self.assertEqual(self.store.load("jarvis"), (fresh_session,))
        self.assertNotIn(old_session, self.store.load("jarvis"))

    def test_delete_tombstone_blocks_load_if_clear_marker_cleanup_fails(self):
        old_session = self.registry.create("jarvis", title="Old transcript")
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        clearing = self.store._clearing_path("jarvis")
        self.store._atomic_write(
            clearing,
            b'{"schema_version":1,"profile_id":"jarvis"}',
        )
        original_unlink = Path.unlink

        def fail_clearing_marker_removal(path, *args, **kwargs):
            if path == clearing:
                raise OSError("simulated clearing marker removal failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_clearing_marker_removal):
            with self.assertRaisesRegex(OSError, "clearing marker removal failure"):
                self.store.delete("jarvis")

        self.assertTrue(self.store._deleted_path("jarvis").exists())
        self.assertTrue(clearing.exists())
        self.assertFalse(self.store._path("jarvis").exists())
        self.assertFalse(self.store._backup_path("jarvis").exists())
        self.assertEqual(AssistantSessionStore(self.directory).load("jarvis"), ())

        fresh_session = self.registry.create("jarvis", title="Fresh after deletion")
        self.store.save("jarvis", [fresh_session])
        self.assertFalse(self.store._deleted_path("jarvis").exists())
        self.assertFalse(clearing.exists())
        self.assertEqual(self.store.load("jarvis"), (fresh_session,))

    def test_delete_supersedes_clear_marker_even_when_both_snapshots_are_absent(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        clearing = self.store._clearing_path("jarvis")
        self.store._atomic_write(
            clearing,
            b'{"schema_version":1,"profile_id":"jarvis"}',
        )
        self.assertFalse(self.store._path("jarvis").exists())
        self.assertFalse(self.store._backup_path("jarvis").exists())

        self.assertTrue(self.store.delete("jarvis"))
        self.assertTrue(self.store._deleted_path("jarvis").exists())
        self.assertFalse(clearing.exists())
        self.assertEqual(self.store.load("jarvis"), ())

        fresh_session = self.registry.create("jarvis", title="New profile after delete")
        self.store.save("jarvis", [fresh_session])
        self.assertFalse(self.store._deleted_path("jarvis").exists())
        self.assertEqual(self.store.load("jarvis"), (fresh_session,))

    def test_deleted_profile_tombstone_does_not_hide_another_profile(self):
        jarvis = self.registry.create("jarvis", title="Jarvis retained")
        edith = self.registry.create("edith", title="Edith removed")
        self.store.save("jarvis", [jarvis])
        self.store.save("jarvis", [jarvis])
        self.store.save("edith", [edith])
        self.store.save("edith", [edith])

        self.assertTrue(self.store.delete("edith"))
        restarted = AssistantSessionStore(self.directory)
        self.assertEqual(restarted.load("edith"), ())
        self.assertEqual(restarted.load("jarvis"), (jarvis,))
        self.assertEqual(restarted.recovered_profiles, ())

        replacement = self.registry.create("edith", title="Edith fresh")
        restarted.save("edith", [replacement])
        self.assertEqual(restarted.load("edith"), (replacement,))
        self.assertEqual(restarted.load("jarvis"), (jarvis,))

    def test_delete_without_existing_snapshots_is_idempotent(self):
        self.assertFalse(self.store.delete("edith"))
        self.assertFalse(self.store._deleted_path("edith").exists())
        self.assertEqual(self.store.load("edith"), ())

    def test_failed_reactivation_keeps_tombstone_and_hides_stale_snapshot(self):
        old_session = self.registry.create("edith", title="Deleted")
        self.store.save("edith", [old_session])
        self.store.save("edith", [old_session])
        self.store.delete("edith")
        marker = self.store._deleted_path("edith")
        backup = self.store._backup_path("edith")
        self.assertTrue(marker.exists())

        new_session = self.registry.create("edith", title="Replacement")
        original_unlink = Path.unlink

        def fail_backup_cleanup(path, *args, **kwargs):
            if path == backup:
                raise OSError("simulated stale backup cleanup failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_backup_cleanup):
            with self.assertRaisesRegex(OSError, "stale backup cleanup failure"):
                self.store.save("edith", [new_session])

        self.assertTrue(marker.exists())
        restarted_store = AssistantSessionStore(self.directory)
        self.assertEqual(restarted_store.load("edith"), ())

    def test_failed_tombstone_commit_preserves_both_snapshots(self):
        session = self.registry.create("edith", title="Keep until deletion commits")
        self.store.save("edith", [session])
        self.store.save("edith", [session])
        primary = self.store._path("edith")
        backup = self.store._backup_path("edith")
        marker = self.store._deleted_path("edith")
        original_write = self.store._atomic_write

        def fail_tombstone(destination, payload):
            if destination == marker:
                raise OSError("simulated tombstone commit failure")
            return original_write(destination, payload)

        with patch.object(self.store, "_atomic_write", side_effect=fail_tombstone):
            with self.assertRaisesRegex(OSError, "tombstone commit failure"):
                self.store.delete("edith")

        self.assertTrue(primary.exists())
        self.assertTrue(backup.exists())
        self.assertFalse(marker.exists())
        self.assertEqual(self.store.load("edith"), (session,))

    def test_interrupted_clear_hides_old_primary_and_backup_after_restart(self):
        old_session = self.registry.create("jarvis", title="Private old transcript")
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        marker = self.store._clearing_path("jarvis")
        backup = self.store._backup_path("jarvis")
        primary = self.store._path("jarvis")
        original_write = self.store._atomic_write

        def interrupt_after_backup(destination, payload):
            if destination == primary:
                raise OSError("simulated crash before primary clear commit")
            if destination == backup:
                original_write(destination, payload)
                raise OSError("simulated interruption after backup clear commit")
            if destination == marker:
                original_write(destination, payload)
                return
            original_write(destination, payload)

        with patch.object(self.store, "_atomic_write", side_effect=interrupt_after_backup):
            with self.assertRaisesRegex(OSError, "interruption after backup"):
                self.store.save("jarvis", [], preserve_backup=False)

        # Simulate failure to roll the backup back: the marker must remain and
        # a fresh process must not expose the still-old primary snapshot.
        self.assertTrue(marker.exists())
        restarted = AssistantSessionStore(self.directory)
        self.assertEqual(restarted.load("jarvis"), ())
        self.assertEqual(restarted.recovered_profiles, ())

    def test_successful_clear_commits_both_snapshots_then_removes_marker(self):
        old_session = self.registry.create("jarvis", title="Private transcript")
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [], preserve_backup=False)
        self.assertFalse(self.store._clearing_path("jarvis").exists())
        self.assertEqual(self.store.load("jarvis"), ())
        self.assertEqual(self.store._read_snapshot(self.store._backup_path("jarvis"), "jarvis"), ())
        self.assertEqual(self.store._read_snapshot(self.store._path("jarvis"), "jarvis"), ())

    def test_clear_marker_removal_failure_keeps_both_cleared_snapshots_hidden(self):
        old_session = self.registry.create("jarvis", title="Old private transcript")
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        marker = self.store._clearing_path("jarvis")
        original_unlink = Path.unlink

        def fail_marker_removal(path, *args, **kwargs):
            if path == marker:
                raise OSError("simulated clear marker removal failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_marker_removal):
            with self.assertRaisesRegex(OSError, "marker removal failure"):
                self.store.save("jarvis", [], preserve_backup=False)

        self.assertTrue(marker.exists())
        self.assertEqual(self.store._read_snapshot(self.store._path("jarvis"), "jarvis"), ())
        self.assertEqual(self.store._read_snapshot(self.store._backup_path("jarvis"), "jarvis"), ())
        self.assertEqual(AssistantSessionStore(self.directory).load("jarvis"), ())

        fresh_session = self.registry.create("jarvis", title="Fresh after interrupted clear")
        self.store.save("jarvis", [fresh_session])
        self.assertFalse(marker.exists())
        self.assertEqual(self.store.load("jarvis"), (fresh_session,))
        self.assertEqual(
            self.store._read_snapshot(self.store._backup_path("jarvis"), "jarvis"),
            (fresh_session,),
        )

    def test_explicit_save_finishes_interrupted_clear_without_old_transcript(self):
        old_session = self.registry.create("jarvis", title="Old transcript")
        self.store.save("jarvis", [old_session])
        self.store.save("jarvis", [old_session])
        marker = self.store._clearing_path("jarvis")
        original_write = self.store._atomic_write
        primary = self.store._path("jarvis")
        backup = self.store._backup_path("jarvis")

        def leave_clear_incomplete(destination, payload):
            if destination == marker:
                original_write(destination, payload)
                return
            if destination == backup:
                original_write(destination, payload)
                raise OSError("simulated interrupted clear")
            original_write(destination, payload)

        with patch.object(self.store, "_atomic_write", side_effect=leave_clear_incomplete):
            with self.assertRaisesRegex(OSError, "interrupted clear"):
                self.store.save("jarvis", [], preserve_backup=False)

        self.assertTrue(marker.exists())
        new_session = self.registry.create("jarvis", title="Fresh session")
        self.store.save("jarvis", [new_session])
        self.assertFalse(marker.exists())
        self.assertEqual(self.store.load("jarvis"), (new_session,))
        self.assertNotIn(old_session, self.store.load("jarvis"))
        self.assertEqual(self.store._read_snapshot(backup, "jarvis"), (new_session,))
        self.assertEqual(self.store._read_snapshot(primary, "jarvis"), (new_session,))

    def test_failed_clearing_marker_commit_preserves_both_snapshots(self):
        session = self.registry.create("edith", title="Keep if clear cannot start")
        self.store.save("edith", [session])
        self.store.save("edith", [session])
        primary = self.store._path("edith")
        backup = self.store._backup_path("edith")
        marker = self.store._clearing_path("edith")
        previous_primary = primary.read_bytes()
        previous_backup = backup.read_bytes()
        original_write = self.store._atomic_write

        def fail_marker(destination, payload):
            if destination == marker:
                raise OSError("simulated clear marker commit failure")
            return original_write(destination, payload)

        with patch.object(self.store, "_atomic_write", side_effect=fail_marker):
            with self.assertRaisesRegex(OSError, "clear marker commit failure"):
                self.store.save("edith", [], preserve_backup=False)

        self.assertFalse(marker.exists())
        self.assertEqual(primary.read_bytes(), previous_primary)
        self.assertEqual(backup.read_bytes(), previous_backup)
        self.assertEqual(self.store.load("edith"), (session,))

    def test_unreadable_privacy_marker_fails_closed_instead_of_loading_old_snapshot(self):
        session = self.registry.create("jarvis", title="Must remain private")
        self.store.save("jarvis", [session])
        original_stat = Path.lstat

        for marker in (
            self.store._deleted_path("jarvis"),
            self.store._clearing_path("jarvis"),
        ):
            with self.subTest(marker=marker.suffix):
                def deny_marker_stat(path, *args, **kwargs):
                    if path == marker:
                        raise PermissionError("simulated marker metadata access denial")
                    return original_stat(path, *args, **kwargs)

                with patch.object(Path, "lstat", deny_marker_stat):
                    with self.assertRaisesRegex(PermissionError, "marker metadata access denial"):
                        self.store.load("jarvis")

        self.assertEqual(self.store.load("jarvis"), (session,))

        primary = self.store._path("jarvis")
        previous_primary = primary.read_bytes()
        replacement = self.registry.create("jarvis", title="Must not overwrite while marker is unreadable")
        deleted_marker = self.store._deleted_path("jarvis")

        def deny_deleted_marker_stat(path, *args, **kwargs):
            if path == deleted_marker:
                raise PermissionError("simulated tombstone metadata access denial")
            return original_stat(path, *args, **kwargs)

        with patch.object(Path, "lstat", deny_deleted_marker_stat):
            with self.assertRaisesRegex(PermissionError, "tombstone metadata access denial"):
                self.store.save("jarvis", [replacement])
        self.assertEqual(primary.read_bytes(), previous_primary)
        self.assertEqual(self.store.load("jarvis"), (session,))

    def test_dangling_privacy_marker_symlink_still_blocks_snapshot_recovery(self):
        session = self.registry.create("jarvis", title="Must not reappear")
        self.store.save("jarvis", [session])
        marker = self.store._deleted_path("jarvis")
        try:
            marker.symlink_to(self.directory / "missing-marker-target")
        except (NotImplementedError, OSError) as exc:
            self.skipTest("symbolic links are unavailable: " + str(exc))

        restarted = AssistantSessionStore(self.directory)
        self.assertEqual(restarted.load("jarvis"), ())
        marker.unlink()
        self.assertEqual(restarted.load("jarvis"), (session,))

    def test_interrupted_clear_marker_is_scoped_to_its_profile(self):
        jarvis_session = self.registry.create("jarvis", title="Jarvis history")
        edith_session = self.registry.create("edith", title="Edith history")
        self.store.save("jarvis", [jarvis_session])
        self.store.save("edith", [edith_session])
        self.store._atomic_write(
            self.store._clearing_path("jarvis"),
            b'{"schema_version":1,"profile_id":"jarvis"}',
        )

        restarted = AssistantSessionStore(self.directory)
        self.assertEqual(restarted.load("jarvis"), ())
        self.assertEqual(restarted.load("edith"), (edith_session,))
        self.assertEqual(restarted.recovered_profiles, ())


if __name__ == "__main__":
    unittest.main()
