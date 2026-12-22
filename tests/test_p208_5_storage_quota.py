"""P208.5: library quota accounting and non-destructive inventory."""
import tempfile
import unittest
from pathlib import Path

from core.storage_quota import StorageQuotaError, StorageQuotaManager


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

    def test_warning_and_full_states_follow_user_quota(self):
        (self.root / "large.bin").write_bytes(b"x" * 80)
        usage = self.manager.snapshot()
        self.assertTrue(usage.warning)
        self.assertTrue(usage.full is False)
        self.assertEqual(usage.remaining_bytes, 20)
        self.manager.set_quota(80)
        self.assertTrue(self.manager.snapshot().full)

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

    def test_invalid_quota_and_unsafe_protected_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            StorageQuotaManager(self.root, True)
        with self.assertRaises(ValueError):
            self.manager.protect("../outside")
        with self.assertRaises(ValueError):
            self.manager.set_quota(0)


if __name__ == "__main__":
    unittest.main()
