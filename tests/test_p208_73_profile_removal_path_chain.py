"""P208.73 complete ancestor-chain validation for removal review paths."""
import json
import tempfile
import unittest
from pathlib import Path

from core.profile_removal_status import (
    _directory_chain_snapshot,
    _directory_chain_unchanged,
    list_pending_profile_removals,
)


class ProfileRemovalPathChainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-73-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.profiles = self.config / "batman_profiles.json"
        self.profiles.write_text("{}", encoding="utf-8")
        self.avatars = self.config / "avatars" / "models"
        self.avatars.mkdir(parents=True)
        self.journal = self.config / ".profile-removal-custom.json"
        self.quarantine = self.avatars / (
            ".profile-removal-custom-" + ("a" * 32) + ".pending"
        )
        self.quarantine.mkdir()
        self.journal.write_text(json.dumps({
            "schema_version": 1,
            "profile_id": "custom",
            "display_name": "Custom Assistant",
            "state": "registry_removed_cleanup_pending",
            "archived_session_ids": [],
            "avatar_quarantine": str(self.quarantine),
        }), encoding="utf-8")

    def scan(self, profiles=None, avatars=None):
        return list_pending_profile_removals(
            profiles or self.profiles,
            avatars or self.avatars,
            (),
        )

    def symlink_or_skip(self, link, target, *, directory=True):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")

    def test_symlinked_ancestor_of_journal_root_blocks_entire_scan(self):
        real_parent = self.root / "real-parent"
        real_parent.mkdir()
        real_config = real_parent / "config"
        real_config.mkdir()
        profiles = real_config / "batman_profiles.json"
        profiles.write_text("{}", encoding="utf-8")
        (real_config / self.journal.name).write_bytes(self.journal.read_bytes())
        alias_parent = self.root / "alias-parent"
        self.symlink_or_skip(alias_parent, real_parent)
        result = self.scan(
            profiles=alias_parent / "config" / "batman_profiles.json"
        )
        self.assertEqual(result, {
            "items": [],
            "scan_problem": "journal_directory_not_regular",
        })
        self.assertTrue((real_config / self.journal.name).is_file())

    def test_symlinked_ancestor_of_avatar_root_invalidates_quarantine_evidence(self):
        real_models = self.config / "real-models"
        real_models.mkdir()
        real_quarantine = real_models / self.quarantine.name
        real_quarantine.mkdir()
        alias_models_parent = self.config / "models-alias"
        self.symlink_or_skip(alias_models_parent, self.config)
        alias_models = alias_models_parent / "real-models"
        record = json.loads(self.journal.read_text(encoding="utf-8"))
        record["avatar_quarantine"] = str(alias_models / self.quarantine.name)
        self.journal.write_text(json.dumps(record), encoding="utf-8")
        result = self.scan(avatars=alias_models)
        item = result["items"][0]
        self.assertEqual(item["quarantine_status"], "path_invalid")
        self.assertEqual(item["problem"], "quarantine_root_or_path_unsafe")
        self.assertTrue(real_quarantine.is_dir())

    def test_directory_identity_change_after_snapshot_is_detected(self):
        parent = self.root / "watched"
        parent.mkdir()
        snapshot = _directory_chain_snapshot(parent)
        self.assertIsNotNone(snapshot)
        moved = self.root / "watched-original"
        parent.rename(moved)
        self.symlink_or_skip(parent, moved)
        self.assertFalse(_directory_chain_unchanged(parent, snapshot))
        self.assertTrue(moved.is_dir())

    def test_stable_regular_ancestor_chain_remains_inspectable(self):
        snapshot = _directory_chain_snapshot(self.config)
        self.assertIsNotNone(snapshot)
        self.assertTrue(_directory_chain_unchanged(self.config, snapshot))
        result = self.scan()
        self.assertEqual(result["scan_problem"], "")
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["quarantine_status"], "present_directory")

    def test_symlinked_intermediate_component_is_rejected_even_when_leaf_is_real(self):
        actual = self.root / "actual-parent"
        actual.mkdir()
        leaf = actual / "leaf"
        leaf.mkdir()
        alias = self.root / "alias-parent"
        self.symlink_or_skip(alias, actual)
        snapshot = _directory_chain_snapshot(alias / "leaf")
        self.assertIsNone(snapshot)
        self.assertFalse(_directory_chain_unchanged(alias / "leaf", ()))

    def test_missing_directory_chain_is_safe_but_not_reported_as_present(self):
        missing = self.root / "not-created" / "config"
        snapshot = _directory_chain_snapshot(missing)
        self.assertIsNotNone(snapshot)
        self.assertFalse(_directory_chain_unchanged(missing, snapshot))
        result = list_pending_profile_removals(
            missing / "batman_profiles.json", self.avatars, ()
        )
        self.assertEqual(result, {"items": [], "scan_problem": ""})


if __name__ == "__main__":
    unittest.main()
