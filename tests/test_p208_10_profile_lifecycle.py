"""P208.10 transactional custom assistant profile lifecycle regressions."""
import json
import tempfile
import unittest
import shutil
from pathlib import Path

from core.assistant_sessions import AssistantSession, SessionMessage
from unittest import mock

from core.assistant_profiles import DEFAULTS, Profile, load_profiles, save_profiles
from core.assistant_sessions import AssistantSessionRegistry
from core.assistant_session_store import AssistantSessionStore
from core.conversation_archive import ConversationArchiveStore
from core.profile_lifecycle import AssistantProfileLifecycle


class FakeAvatarStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.allowed = set(DEFAULTS) | {"custom_one"}
        self.hud = set()

    def profile_dir(self, profile_id):
        if profile_id not in self.allowed:
            raise ValueError("unknown profile")
        return self.root / profile_id

    def hud_enabled(self, profile_id):
        return profile_id in self.hud

    def set_hud_enabled(self, profile_id, enabled):
        if enabled:
            self.hud.add(profile_id)
        else:
            self.hud.discard(profile_id)


class ProfileLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.profiles_path = self.root / "config" / "batman_profiles.json"
        self.profiles = dict((item.id, item) for item in DEFAULTS)
        self.profiles["custom_one"] = Profile(
            "custom_one", "Custom One", "A custom assistant persona", "shared_persona"
        )
        save_profiles(self.profiles_path, self.profiles)
        self.session_store = AssistantSessionStore(
            self.root / "conversations", backup_directory=self.root / "backups"
        )
        self.profile_map = dict(self.profiles)
        self.registry = AssistantSessionRegistry(
            profile_exists=lambda profile_id: profile_id in self.profile_map,
            store=self.session_store,
            restore_profiles=tuple(self.profile_map),
        )
        self.archive_store = ConversationArchiveStore(self.root / "archives")
        self.avatar_store = FakeAvatarStore(self.root / "avatars")
        self.avatar_store.profile_dir("custom_one").mkdir()
        (self.avatar_store.profile_dir("custom_one") / "avatar.vrm").write_bytes(b"model")
        self.avatar_store.set_hud_enabled("custom_one", True)
        self.service = AssistantProfileLifecycle(
            profiles_path=self.profiles_path,
            session_registry=self.registry,
            session_store=self.session_store,
            archive_store=self.archive_store,
            avatar_store=self.avatar_store,
        )

    def tearDown(self):
        self.temp.cleanup()

    def _session(self):
        session = self.registry.create("custom_one", title="Project notes")
        return self.registry.append_exchange(
            session.session_id, "custom_one", "Keep this history", "History retained."
        )

    def _remove(self, **overrides):
        args = {
            "confirmed": True,
            "active_profile_id": "alfred",
            "runtime_quiescent": lambda _profile: True,
            "tasks_disposed": lambda _profile: True,
            "backups_disposed": lambda _profile, _paths: True,
        }
        args.update(overrides)
        return self.service.remove_custom_profile("custom_one", **args)

    def test_inventory_counts_owned_data_without_mutating_it(self):
        self._session()
        inventory = self.service.inventory("custom_one")
        self.assertEqual(inventory["active_conversation_count"], 1)
        self.assertTrue(inventory["avatar_data_present"])
        self.assertTrue(inventory["avatar_hud_enabled"])
        self.assertEqual(inventory["persona_ref"], "shared_persona")
        self.assertEqual(len(inventory["active_conversation_ids"]), 1)
        self.assertGreater(inventory["primary_snapshot_bytes"], 0)
        self.assertGreater(inventory["recovery_backup_bytes"], 0)
        self.assertEqual(inventory["avatar_data_bytes"], 5)
        self.assertFalse(inventory["avatar_backup_present"])
        self.assertEqual(inventory["avatar_backup_bytes"], 0)

    def test_builtin_profiles_are_never_removable(self):
        with self.assertRaises(PermissionError):
            self.service.remove_custom_profile(
                "alfred", confirmed=True, active_profile_id="jarvis",
                runtime_quiescent=lambda _p: True, tasks_disposed=lambda _p: True,
                backups_disposed=lambda _p, _paths: True,
            )

    def test_active_profile_requires_switch_before_removal(self):
        with self.assertRaisesRegex(ValueError, "active assistant"):
            self._remove(active_profile_id="custom_one")

    def test_confirmation_and_all_safety_guards_are_mandatory(self):
        with self.assertRaises(PermissionError):
            self._remove(confirmed=False)
        with self.assertRaisesRegex(RuntimeError, "windows or response workers"):
            self._remove(runtime_quiescent=lambda _p: False)
        with self.assertRaisesRegex(RuntimeError, "Delegated tasks"):
            self._remove(tasks_disposed=lambda _p: False)

    def test_recovery_backup_disposition_is_required_before_any_deletion(self):
        self._session()
        observed = []
        with self.assertRaisesRegex(RuntimeError, "Recovery backups were not exported"):
            self._remove(backups_disposed=lambda profile, paths: observed.extend(paths) or False)
        self.assertTrue(observed)
        self.assertTrue(all(Path(path).exists() for path in observed))
        self.assertEqual(len(self.registry.list_sessions(profile_id="custom_one")), 1)
        self.assertIn("custom_one", load_profiles(self.profiles_path))

    def test_vrm_backup_directory_is_in_inventory_and_requires_disposition(self):
        backup_dir = self.avatar_store.root / ".backups" / "custom_one"
        backup_dir.mkdir(parents=True)
        (backup_dir / "older-model.vrm").write_bytes(b"retained-vrm")
        inventory = self.service.inventory("custom_one")
        self.assertTrue(inventory["avatar_backup_present"])
        self.assertEqual(inventory["avatar_backup_bytes"], len(b"retained-vrm"))
        self.assertEqual(Path(inventory["avatar_backup_path"]), backup_dir)

        observed = []
        with self.assertRaisesRegex(RuntimeError, "Recovery backups were not exported"):
            self._remove(backups_disposed=lambda profile, paths: observed.extend(paths) or False)
        self.assertIn(backup_dir, observed)
        self.assertEqual((backup_dir / "older-model.vrm").read_bytes(), b"retained-vrm")
        self.assertIn("custom_one", load_profiles(self.profiles_path))
        self.assertTrue(self.avatar_store.profile_dir("custom_one").exists())

    def test_profile_removal_never_deletes_retained_vrm_backups(self):
        backup_dir = self.avatar_store.root / ".backups" / "custom_one"
        backup_dir.mkdir(parents=True)
        backup_file = backup_dir / "older-model.vrm"
        backup_file.write_bytes(b"recoverable-model")
        result = self._remove()
        self.assertTrue(result["removed"])
        self.assertTrue(backup_file.is_file())
        self.assertEqual(backup_file.read_bytes(), b"recoverable-model")
        self.assertFalse(self.avatar_store.profile_dir("custom_one").exists())

    def test_unsafe_vrm_backup_tree_blocks_profile_removal(self):
        backup_root = self.avatar_store.root / ".backups"
        backup_root.mkdir()
        backup_path = backup_root / "custom_one"
        backup_path.write_text("not a backup directory", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "regular directory"):
            self._remove()
        self.assertTrue(backup_path.is_file())
        self.assertIn("custom_one", load_profiles(self.profiles_path))

    def test_symlink_inside_vrm_backup_tree_blocks_profile_removal(self):
        backup_dir = self.avatar_store.root / ".backups" / "custom_one"
        backup_dir.mkdir(parents=True)
        external = self.root / "external.vrm"
        external.write_bytes(b"outside-profile-data")
        link = backup_dir / "linked-model.vrm"
        try:
            link.symlink_to(external)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self._remove()
        self.assertTrue(external.is_file())
        self.assertTrue(link.is_symlink())
        self.assertIn("custom_one", load_profiles(self.profiles_path))

    def test_backup_only_conversations_are_archived_before_backup_deletion(self):
        live = self._session()
        extra = AssistantSession(
            "backup_only_01", "custom_one", "Older recovery conversation",
            100.0, 101.0, None,
            (SessionMessage("user", "Older content", 100.0),), False,
        )
        self.session_store.save("custom_one", [live, extra])
        self.session_store.save("custom_one", [live])
        result = self._remove()
        self.assertTrue(result["removed"])
        archived = {
            item.session.session_id: item.session
            for item in self.archive_store.list_archives("custom_one")
        }
        self.assertEqual(archived[live.session_id], live)
        self.assertEqual(archived[extra.session_id], extra)

    def test_removal_archives_history_before_deleting_live_snapshots(self):
        session = self._session()
        result = self._remove()
        self.assertTrue(result["removed"])
        self.assertEqual(result["archived_conversation_count"], 1)
        self.assertTrue(result["shared_persona_preserved"])
        self.assertNotIn("custom_one", load_profiles(self.profiles_path))
        self.assertEqual(self.archive_store.list_archives("custom_one")[0].session, session)
        self.assertFalse(self.session_store._path("custom_one").exists())
        self.assertTrue(self.session_store._deleted_path("custom_one").exists())
        self.assertFalse(self.avatar_store.profile_dir("custom_one").exists())
        self.assertFalse(self.avatar_store.hud_enabled("custom_one"))

    def test_existing_archive_is_retained_when_profile_is_removed(self):
        session = self._session()
        self.archive_store.archive(session, assistant_name="Custom One")
        result = self._remove()
        self.assertTrue(result["removed"])
        archived = self.archive_store.list_archives("custom_one")
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0].session, session)

    def test_registry_failure_restores_live_sessions_avatar_and_hud(self):
        session = self._session()
        with mock.patch("core.profile_lifecycle.save_profiles", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self._remove()
        self.assertIn("custom_one", load_profiles(self.profiles_path))
        self.assertEqual(self.registry.list_sessions(profile_id="custom_one"), (session,))
        self.assertEqual(self.session_store.load("custom_one"), (session,))
        self.assertTrue(self.avatar_store.profile_dir("custom_one").exists())
        self.assertTrue(self.avatar_store.hud_enabled("custom_one"))
        self.assertFalse(self.service._journal_path("custom_one").exists())

    def test_unverified_archive_failure_keeps_live_conversation(self):
        session = self._session()
        class BrokenArchive:
            def archive(self, *_args, **_kwargs):
                raise OSError("archive volume unavailable")
            def list_archives(self, **_kwargs):
                return ()
        service = AssistantProfileLifecycle(
            profiles_path=self.profiles_path,
            session_registry=self.registry,
            session_store=self.session_store,
            archive_store=BrokenArchive(),
            avatar_store=self.avatar_store,
        )
        with self.assertRaisesRegex(OSError, "archive volume"):
            service.remove_custom_profile(
                "custom_one", confirmed=True, active_profile_id="alfred",
                runtime_quiescent=lambda _p: True, tasks_disposed=lambda _p: True,
                backups_disposed=lambda _p, _paths: True,
            )
        self.assertEqual(self.registry.list_sessions(profile_id="custom_one"), (session,))
        self.assertIn("custom_one", load_profiles(self.profiles_path))

    def test_pending_avatar_cleanup_recovery_is_confined_to_owned_quarantine(self):
        profiles = load_profiles(self.profiles_path)
        profiles.pop("custom_one")
        save_profiles(self.profiles_path, profiles)
        quarantine = self.avatar_store.root / (
            ".profile-removal-custom_one-" + ("a" * 32) + ".pending"
        )
        quarantine.mkdir()
        (quarantine / "avatar.vrm").write_bytes(b"staged")
        journal = self.service._journal_path("custom_one")
        journal.parent.mkdir(parents=True, exist_ok=True)
        journal.write_text(json.dumps({
            "schema_version": 1,
            "profile_id": "custom_one",
            "state": "registry_removed_cleanup_pending",
            "avatar_quarantine": str(quarantine),
        }), encoding="utf-8")
        if getattr(shutil.rmtree, "avoids_symlink_attacks", False):
            self.assertTrue(self.service.recover_pending_cleanup("custom_one"))
            self.assertFalse(quarantine.exists())
            self.assertFalse(journal.exists())
        else:
            with self.assertRaisesRegex(OSError, "descriptor-safe recursive cleanup"):
                self.service.recover_pending_cleanup("custom_one")
            self.assertTrue(quarantine.is_dir())
            self.assertEqual((quarantine / "avatar.vrm").read_bytes(), b"staged")
            self.assertTrue(journal.is_file())

    def test_pending_cleanup_rejects_paths_outside_avatar_root(self):
        profiles = load_profiles(self.profiles_path)
        profiles.pop("custom_one")
        save_profiles(self.profiles_path, profiles)
        outside = self.root / "outside.pending"
        outside.mkdir()
        journal = self.service._journal_path("custom_one")
        journal.write_text(json.dumps({
            "schema_version": 1,
            "profile_id": "custom_one",
            "state": "registry_removed_cleanup_pending",
            "avatar_quarantine": str(outside),
        }), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside its owned quarantine"):
            self.service.recover_pending_cleanup("custom_one")
        self.assertTrue(outside.exists())


if __name__ == "__main__":
    unittest.main()
