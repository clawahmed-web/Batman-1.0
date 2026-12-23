"""P208.51: isolated per-assistant memory quota and non-destructive enforcement.

Includes legacy JARVIS single-file admission and symlinked settings-parent tests to prevent cross-profile charging and path traversal.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from core import assistant_memory_quota as quota
from memory import memory_manager as mm


class AssistantMemoryQuotaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.settings = self.root / "config" / "assistant_memory_quotas.json"
        self.memory = self.root / "memory" / "profiles" / "jarvis" / "long_term.json"
        self.settings_patch = patch.object(quota, "_settings_path", return_value=self.settings)
        self.settings_patch.start()
        self.addCleanup(self.settings_patch.stop)

    def test_default_quota_snapshot_is_read_only(self):
        snapshot = quota.assistant_memory_quota_snapshot("jarvis", self.memory)
        self.assertEqual(snapshot["quota_bytes"], quota.DEFAULT_QUOTA_BYTES)
        self.assertEqual(snapshot["used_bytes"], 0)
        self.assertEqual(snapshot["remaining_bytes"], quota.DEFAULT_QUOTA_BYTES)
        self.assertFalse(self.settings.exists())
        self.assertFalse(self.memory.exists())

    def test_quota_settings_symlink_is_rejected_without_touching_target(self):
        target = self.root / "external-quota-settings.json"
        target.write_text(json.dumps({
            "schema_version": 1,
            "default_quota_bytes": quota.DEFAULT_QUOTA_BYTES,
            "warning_ratio": quota.DEFAULT_WARNING_RATIO,
            "profiles": {},
        }), encoding="utf-8")
        self.settings.parent.mkdir(parents=True)
        self.settings.symlink_to(target)
        with self.assertRaises(quota.AssistantMemoryQuotaError):
            quota.assistant_memory_quota_snapshot("jarvis", self.memory)
        self.assertTrue(target.exists())
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["profiles"], {})

    def test_quota_settings_parent_symlink_is_rejected(self):
        target = self.root / "external-config"
        target.mkdir()
        self.settings.parent.symlink_to(target, target_is_directory=True)
        with self.assertRaises(quota.AssistantMemoryQuotaError):
            quota.assistant_memory_quota_snapshot("jarvis", self.memory)
        self.assertEqual(list(target.iterdir()), [])

    def test_memory_symlink_is_rejected_before_quota_admission(self):
        target = self.root / "outside-memory.json"
        target.write_text('{"notes": {}}', encoding="utf-8")
        self.memory.parent.mkdir(parents=True)
        self.memory.symlink_to(target)
        with self.assertRaises(quota.AssistantMemoryQuotaError):
            quota.reserve_assistant_memory_write("jarvis", self.memory, 100)
        self.assertEqual(target.read_text(encoding="utf-8"), '{"notes": {}}')

    def test_quota_is_independent_per_assistant(self):
        quota.set_assistant_memory_quota("jarvis", 2048)
        self.assertEqual(quota.assistant_memory_quota_snapshot("jarvis", self.memory)["quota_bytes"], 2048)
        other = self.root / "memory" / "profiles" / "alfred" / "long_term.json"
        self.assertEqual(
            quota.assistant_memory_quota_snapshot("alfred", other)["quota_bytes"],
            quota.DEFAULT_QUOTA_BYTES,
        )

    def test_legacy_jarvis_snapshot_does_not_count_other_profiles(self):
        legacy = self.root / "memory" / "long_term.json"
        other = self.root / "memory" / "profiles" / "alfred" / "long_term.json"
        legacy.parent.mkdir(parents=True)
        other.parent.mkdir(parents=True)
        legacy.write_bytes(b"jarvis")
        other.write_bytes(b"x" * 5000)
        quota.set_assistant_memory_quota("jarvis", 100)
        snapshot = quota.assistant_memory_quota_snapshot("jarvis", legacy)
        self.assertEqual(snapshot["used_bytes"], len(b"jarvis"))
        self.assertEqual(snapshot["remaining_bytes"], 94)

    def test_legacy_jarvis_write_does_not_charge_other_profiles(self):
        legacy = self.root / "memory" / "long_term.json"
        other = self.root / "memory" / "profiles" / "alfred" / "long_term.json"
        legacy.parent.mkdir(parents=True)
        other.parent.mkdir(parents=True)
        legacy.write_bytes(b\'{"notes": {}}\')
        other.write_bytes(b"x" * 5000)
        payload = {"notes": {"fact": {"value": "ok"}}}
        expected = len(json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8"))
        quota.set_assistant_memory_quota("jarvis", expected)
        with patch.object(mm, "_profile_memory_path", return_value=legacy):
            mm.save_memory(payload, "jarvis")
        self.assertEqual(legacy.stat().st_size, expected)
        self.assertEqual(other.stat().st_size, 5000)

    def test_legacy_jarvis_write_over_quota_is_rejected_without_overwrite(self):
        legacy = self.root / "memory" / "long_term.json"
        legacy.parent.mkdir(parents=True)
        original = b'{"notes":{}}'
        legacy.write_bytes(original)
        quota.set_assistant_memory_quota("jarvis", len(original) + 1)
        with patch.object(mm, "_profile_memory_path", return_value=legacy):
            with self.assertRaises(mm.MemoryQuotaExceeded):
                mm.save_memory({"notes": {"fact": {"value": "too large"}}}, "jarvis")
        self.assertEqual(legacy.read_bytes(), original)

    def test_snapshot_reports_used_remaining_and_warning_threshold(self):
        self.memory.parent.mkdir(parents=True)
        self.memory.write_bytes(b"x" * 86)
        quota.set_assistant_memory_quota("jarvis", 100)
        snapshot = quota.assistant_memory_quota_snapshot("jarvis", self.memory)
        self.assertEqual(snapshot["used_bytes"], 86)
        self.assertEqual(snapshot["remaining_bytes"], 14)
        self.assertTrue(snapshot["warning"])
        self.assertFalse(snapshot["full"])

    def test_other_files_in_same_assistant_root_count_toward_quota(self):
        self.memory.parent.mkdir(parents=True)
        (self.memory.parent / "memory-index.json").write_bytes(b"x" * 90)
        quota.set_assistant_memory_quota("jarvis", 100)
        with patch.object(mm, "_profile_memory_path", return_value=self.memory):
            with self.assertRaises(mm.MemoryQuotaExceeded):
                mm.save_memory({"notes": {"fact": {"value": "new memory"}}}, "jarvis")
        self.assertFalse(self.memory.exists())

    def test_write_that_would_exceed_quota_is_rejected_without_overwrite(self):
        original = b'{"notes":{"keep":{"value":"old"}}}'
        self.memory.parent.mkdir(parents=True)
        self.memory.write_bytes(original)
        quota.set_assistant_memory_quota("jarvis", len(original) + 2)
        with patch.object(mm, "_profile_memory_path", return_value=self.memory):
            with self.assertRaises(mm.MemoryQuotaExceeded):
                mm.save_memory({"notes": {"keep": {"value": "a much larger replacement value"}}}, "jarvis")
        self.assertEqual(self.memory.read_bytes(), original)

    def test_new_write_at_exact_quota_is_allowed(self):
        payload = {"notes": {"fact": {"value": "kept"}}}
        expected = len(json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8"))
        quota.set_assistant_memory_quota("jarvis", expected)
        with patch.object(mm, "_profile_memory_path", return_value=self.memory):
            mm.save_memory(payload, "jarvis")
        self.assertEqual(self.memory.stat().st_size, expected)

    def test_quota_reduction_does_not_delete_existing_memory(self):
        self.memory.parent.mkdir(parents=True)
        original = b'{"notes":{"keep":{"value":"still here"}}}'
        self.memory.write_bytes(original)
        quota.set_assistant_memory_quota("jarvis", 8)
        snapshot = quota.assistant_memory_quota_snapshot("jarvis", self.memory)
        self.assertTrue(snapshot["full"])
        self.assertEqual(snapshot["used_bytes"], len(original))
        self.assertEqual(self.memory.read_bytes(), original)

    def test_manual_memory_reduction_is_allowed_after_quota_reduction(self):
        self.memory.parent.mkdir(parents=True)
        self.memory.write_text(json.dumps({"notes": {"remove": {"value": "long" * 50}}}))
        quota.set_assistant_memory_quota("jarvis", 8)
        with patch.object(mm, "_profile_memory_path", return_value=self.memory):
            mm.save_memory({"notes": {}}, "jarvis")
        self.assertEqual(json.loads(self.memory.read_text()), {"notes": {}})

    def test_corrupt_quota_settings_fail_closed_without_memory_change(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text("{broken", encoding="utf-8")
        original = b'{"notes":{"keep":{"value":"safe"}}}'
        self.memory.parent.mkdir(parents=True)
        self.memory.write_bytes(original)
        with patch.object(mm, "_profile_memory_path", return_value=self.memory):
            with self.assertRaises(mm.MemoryQuotaSettingsError):
                mm.save_memory({"notes": {"new": {"value": "blocked"}}}, "jarvis")
        self.assertEqual(self.memory.read_bytes(), original)

    def test_session_summary_write_uses_same_quota_guard(self):
        original = b'{"sessions":[]}'
        self.memory.parent.mkdir(parents=True)
        self.memory.write_bytes(original)
        quota.set_assistant_memory_quota("jarvis", len(original) + 1)
        with patch.object(mm, "_profile_memory_path", return_value=self.memory), patch.object(
            mm, "_active_profile_id", return_value="jarvis"
        ):
            with self.assertRaises(mm.MemoryQuotaExceeded):
                mm.save_session_summary("This summary cannot fit")
        self.assertEqual(self.memory.read_bytes(), original)

    def test_invalid_quota_and_profile_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            quota.set_assistant_memory_quota("Jarvis/../other", 1024)
        with self.assertRaises(ValueError):
            quota.set_assistant_memory_quota("jarvis", True)
        with self.assertRaises(ValueError):
            quota.set_assistant_memory_quota("jarvis", 0)


if __name__ == "__main__":
    unittest.main()
